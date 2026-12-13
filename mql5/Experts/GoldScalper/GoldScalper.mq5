//+------------------------------------------------------------------+
//| GoldScalper.mq5 - Phase 1 skeleton. Wires the modules together.   |
//| Sends NO orders: every decision is WAIT until later phases.       |
//| Refuses to run on a real account (development rule 12).           |
//+------------------------------------------------------------------+
#property copyright "Gold Scalper project"
#property version   "0.10"

#include <GoldScalper/Types.mqh>
#include <GoldScalper/Logger.mqh>
#include <GoldScalper/Config.mqh>
#include <GoldScalper/SymbolSpec.mqh>
#include <GoldScalper/ServerTime.mqh>
#include <GoldScalper/MarketData.mqh>
#include <GoldScalper/Features.mqh>
#include <GoldScalper/MarketAnalysis.mqh>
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
COpportunityScorer g_scorer;
CRiskManager      g_risk;
CExecutionEngine  g_exec;
CPositionManager  g_positions;
CGuardrails       g_guard;
string            g_symbol;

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
   if(g_md.IsNewBar(PERIOD_M1))  g_features.OnNewBar(g_md, PERIOD_M1);
   if(g_md.IsNewBar(PERIOD_M15)) g_features.OnNewBar(g_md, PERIOD_M15);
   if(g_md.IsNewBar(PERIOD_H1))  g_features.OnNewBar(g_md, PERIOD_H1);
   if(g_md.IsNewBar(PERIOD_H4))  g_features.OnNewBar(g_md, PERIOD_H4);

   SMarketView view;
   view.ready = false;
   if(!g_analysis.Evaluate(g_features, view))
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
   // Phase 9: config reload, lock state, connection checks.
  }

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
  {
   g_exec.OnTradeTransaction(trans, request, result);
  }
