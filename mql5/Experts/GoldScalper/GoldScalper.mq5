//+------------------------------------------------------------------+
//| GoldScalper.mq5 - Phase 3: market analysis live, logs the view.  |
//| Sends NO orders: every decision is WAIT until later phases.       |
//| Refuses to run on a real account (development rule 12).           |
//+------------------------------------------------------------------+
#property copyright "Gold Scalper project"
#property version   "1.00"
#property tester_file "GoldScalper\\news_events.csv"

#include <GoldScalper/Types.mqh>
#include <GoldScalper/Logger.mqh>
#include <GoldScalper/Config.mqh>
#include <GoldScalper/SymbolSpec.mqh>
#include <GoldScalper/ServerTime.mqh>
#include <GoldScalper/MarketData.mqh>
#include <GoldScalper/Features.mqh>
#include <GoldScalper/MarketAnalysis.mqh>
#include <GoldScalper/News.mqh>
#include <GoldScalper/Strategy.mqh>
#include <GoldScalper/Scoring.mqh>
#include <GoldScalper/Risk.mqh>
#include <GoldScalper/Execution.mqh>
#include <GoldScalper/PositionManager.mqh>
#include <GoldScalper/Guardrails.mqh>

input string InpConfigFile = "GoldScalper\\config.json";   // relative to MQL5/Files

CLogger           g_log;
SGsConfig         g_cfg;
SSymbolSpec       g_spec;
CMarketData       g_md;
CFeatures         g_features;
CMarketAnalysis   g_analysis;
CNewsFilter       g_news;
datetime          g_lastViewLog = 0;
COpportunityScorer g_scorer;
CRiskManager      g_risk;
CExecutionEngine  g_exec;
CPositionManager  g_positions;
CGuardrails       g_guard;
string            g_symbol;

//+------------------------------------------------------------------+
string Px(const double v) { return GsReady(v) ? DoubleToString(v, 2) : "-"; }

string ViewToString(const SMarketView &v)
  {
   string regimes[] = {"UNKNOWN", "TREND_UP", "TREND_DN", "RANGE", "HIGH_VOL", "LOW_VOL"};
   return StringFormat("ready=%s regime=%s h1=%d h4=%d adx=%s atrM1=%s atrM15=%s vol=%s rsiM1=%s struct=%d "
                       "sweep=%d(%s) pdh=%s pdl=%s asia=%s/%s res=%s sup=%s ticks/min=%d imb=%.2f spread=%.0f ok=%s sess=%s news=%s",
                       v.ready ? "yes" : "no", regimes[(int)v.regime], v.trendDirH1, v.trendDirH4, Px(v.adxH1),
                       Px(v.atrM1), Px(v.atrM15), Px(v.volRatio), Px(v.rsiM1), v.structure, v.sweepDir, v.sweepLevel,
                       Px(v.prevDayHigh), Px(v.prevDayLow), Px(v.asianHigh), Px(v.asianLow), Px(v.resistance), Px(v.support),
                       v.tickRatePerMin, v.tickImbalance, v.spreadPoints, v.spreadOk ? "yes" : "no",
                       v.inSession ? "yes" : "no", v.newsBlackout ? "yes" : "no");
  }

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
  {
   g_exec.OnTradeTransaction(trans, request, result);
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   g_log.Info("Init", "GoldScalper " + GS_VERSION + " starting");

   if(CSymbolSpecReader::IsRealAccount() && !MQLInfoInteger(MQL_TESTER))
     {
      g_log.Error("Init", "REFUSED: real account. Development and testing use demo only.");
      return INIT_FAILED;
     }

   string errors, undecided;
   if(!CConfigLoader::Load(InpConfigFile, g_cfg, errors, undecided))
     {
      g_log.Error("Config", errors);
      return INIT_PARAMETERS_INCORRECT;
     }
   if(undecided != "")
      g_log.Warn("Config", "not decided yet, trading stays disabled: " + undecided);

   g_symbol = (g_cfg.symbol != "" ? g_cfg.symbol : _Symbol);
   string err;
   if(!CSymbolSpecReader::Read(g_symbol, g_spec, err))
     {
      g_log.Error("SymbolSpec", err);
      return INIT_FAILED;
     }
   g_log.Info("SymbolSpec", CSymbolSpecReader::ToJson(g_spec));

   if(!g_md.Init(g_symbol))
     {
      g_log.Error("MarketData", "cannot select " + g_symbol);
      return INIT_FAILED;
     }

   if(!g_features.Init(g_symbol, GetPointer(g_analysis)))
      g_log.Warn("Features", "history warm-up incomplete, analysis stays not ready");
   // the warm-up already holds the last closed bars: consume the first new-bar signal
   g_md.IsNewBar(PERIOD_H4); g_md.IsNewBar(PERIOD_H1); g_md.IsNewBar(PERIOD_M15); g_md.IsNewBar(PERIOD_M1);
   g_news.Refresh(TimeTradeServer());
   g_log.Info("News", (g_news.Available() ? "calendar ok, " + IntegerToString(g_news.Count()) + " high-impact USD events loaded"
                                          : "calendar NOT available: blackout assumed while news windows are set"));

   EventSetTimer(1);
   g_log.Info("Init", "ready on " + g_symbol + ", server day " + CServerTime::DayKey(TimeTradeServer()) +
              ", offset UTC" + (g_spec.serverOffsetHours >= 0 ? "+" : "") + IntegerToString(g_spec.serverOffsetHours));
   return INIT_SUCCEEDED;
  }

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   EventKillTimer();
   g_log.Info("Deinit", "reason " + IntegerToString(reason));
  }

//+------------------------------------------------------------------+
void OnTick()
  {
   if(!g_md.OnTick())
      return;

   g_features.OnTick(g_md);
   // higher timeframes first, same order as the Python research driver
   if(g_md.IsNewBar(PERIOD_H4))  g_features.OnNewBar(g_md, PERIOD_H4);
   if(g_md.IsNewBar(PERIOD_H1))  g_features.OnNewBar(g_md, PERIOD_H1);
   if(g_md.IsNewBar(PERIOD_M15)) g_features.OnNewBar(g_md, PERIOD_M15);
   if(g_md.IsNewBar(PERIOD_M1))  g_features.OnNewBar(g_md, PERIOD_M1);

   datetime now = TimeTradeServer();
   SMarketView view;
   bool ready = g_analysis.View(now, g_md.Bid(), g_md.SpreadPoints(), (double)g_cfg.maxSpreadPoints,
                                g_cfg.sessionLondon, g_cfg.sessionNewYork,
                                g_news.InBlackout(now, (int)g_cfg.newsBlackoutBefore, (int)g_cfg.newsBlackoutAfter),
                                g_features.TickRate(), g_features.TickImbalance(), view)
                && g_features.Ready();
   if(now - g_lastViewLog >= 900)
     {
      g_lastViewLog = now;
      g_log.Info("View", ViewToString(view));
     }
   if(!ready)
      return;                                   // WAIT: analysis not ready

   g_positions.Manage(view);

   string why;
   if(!g_guard.CanOpenNew(g_cfg, why))
      return;                                   // WAIT: guardrails block entries

   SSignal candidates[];
   SSignal chosen;
   chosen.decision = GS_WAIT;
   if(g_scorer.Decide(view, candidates, chosen) == GS_WAIT)
      return;

   double volume;
   if(!g_risk.Approve(chosen, g_spec, g_cfg, volume, why))
     {
      g_log.Info("Risk", "rejected: " + why);
      return;
     }
   if(!g_exec.Submit(chosen, volume, why))
      g_log.Warn("Execution", why);
  }

//+------------------------------------------------------------------+
void OnTimer()
  {
   g_news.Refresh(TimeTradeServer());
   // Phase 9: config reload, lock state, connection checks.
  }

