//+------------------------------------------------------------------+
//| RunTests.mq5 - unit tests for MQL5 modules. Run as a script;      |
//| result is printed to the Experts log. Sends no orders.            |
//+------------------------------------------------------------------+
#property copyright "Gold Scalper project"
#property version   "1.00"

#include <GoldScalper/Types.mqh>
#include <GoldScalper/Config.mqh>
#include <GoldScalper/ServerTime.mqh>
#include <GoldScalper/Scoring.mqh>
#include <GoldScalper/Risk.mqh>
#include <GoldScalper/Guardrails.mqh>

int g_pass = 0, g_fail = 0;

void Check(const bool cond, const string name)
  {
   if(cond) g_pass++;
   else { g_fail++; Print("FAIL: ", name); }
  }

string BaseConfig(const string tradingEnabled, const string extra)
  {
   return "{\"TRADING_ENABLED\": " + tradingEnabled + ", \"SYMBOL\": \"XAUUSD\", \"MAGIC_NUMBER\": 26121301," +
          "\"RISK_PER_TRADE_PCT\": 0.5, \"MAX_RISK_PER_TRADE_PCT\": 1.0, \"MAX_OPEN_POSITIONS\": 1, \"MAX_DAILY_TRADES\": 8," +
          "\"DAILY_PROFIT_TARGET_USD\": 1.0, \"DAILY_MAX_LOSS_USD\": 1.5, \"WEEKLY_MAX_LOSS_USD\": 4," +
          "\"MAX_CONSECUTIVE_LOSSES\": 3, \"LOSS_COOLDOWN_MINUTES\": 60, \"TARGET_CLOSE_POLICY\": \"close_all_bot_positions\"," +
          "\"SESSION_LONDON\": \"10:00-13:00\", \"SESSION_NEWYORK\": \"15:30-19:00\"," +
          "\"NEWS_BLACKOUT_MINUTES_BEFORE\": 15, \"NEWS_BLACKOUT_MINUTES_AFTER\": 15, \"MAX_SPREAD_POINTS\": 300" + extra + "}";
  }

void TestConfig()
  {
   SGsConfig c;
   string e, u;
   Check(CConfigLoader::FromText(BaseConfig("true", ""), c, e, u), "full config valid: " + e);
   Check(c.riskPct == 0.5 && c.maxOpenPositions == 1 && c.sessionLondon == "10:00-13:00", "values parsed");

   Check(!CConfigLoader::FromText(BaseConfig("true", ", \"EXTRA\": 1"), c, e, u), "unknown key rejected");
   Check(!CConfigLoader::FromText("{\"TRADING_ENABLED\": false}", c, e, u), "missing keys rejected");
   Check(!CConfigLoader::FromText("{\"A\": {\"b\": 1}}", c, e, u), "nested rejected");
   Check(!CConfigLoader::FromText("not json", c, e, u), "garbage rejected");

   string t = BaseConfig("true", "");
   StringReplace(t, "\"MAX_OPEN_POSITIONS\": 1", "\"MAX_OPEN_POSITIONS\": 2");
   Check(!CConfigLoader::FromText(t, c, e, u), "2 positions rejected");

   t = BaseConfig("true", "");
   StringReplace(t, "\"MAX_RISK_PER_TRADE_PCT\": 1.0", "\"MAX_RISK_PER_TRADE_PCT\": 12.0");
   Check(!CConfigLoader::FromText(t, c, e, u), "risk above hard cap rejected");

   t = BaseConfig("true", "");
   StringReplace(t, "\"WEEKLY_MAX_LOSS_USD\": 4", "\"WEEKLY_MAX_LOSS_USD\": 0");
   Check(!CConfigLoader::FromText(t, c, e, u), "trading with undecided weekly limit rejected");
   t = BaseConfig("false", "");
   StringReplace(t, "\"WEEKLY_MAX_LOSS_USD\": 4", "\"WEEKLY_MAX_LOSS_USD\": 0");
   Check(CConfigLoader::FromText(t, c, e, u) && StringFind(u, "WEEKLY_MAX_LOSS_USD") >= 0, "undecided allowed when disabled");

   t = BaseConfig("true", "");
   StringReplace(t, "\"10:00-13:00\"", "\"8-12\"");
   Check(!CConfigLoader::FromText(t, c, e, u), "bad session rejected");
  }

void TestServerTime()
  {
   datetime wed = StringToTime("2026.12.16 13:45");   // Wednesday
   Check(CServerTime::DayKey(wed) == "2026-12-16", "day key");
   Check(CServerTime::WeekKey(wed) == "2026-12-14", "week key mid-week");
   Check(CServerTime::WeekKey(StringToTime("2026.12.20 10:00")) == "2026-12-14", "week key Sunday");
   Check(CServerTime::WeekKey(StringToTime("2026.12.14 00:00")) == "2026-12-14", "week key Monday 00:00");
   Check(CServerTime::InWindow(wed, "10:00-16:00"), "in window");
   Check(!CServerTime::InWindow(wed, "14:00-16:00"), "before window");
   Check(CServerTime::InWindow(StringToTime("2026.12.16 23:30"), "23:00-01:00"), "window past midnight");
  }

void TestPhase1Safety()
  {
   SMarketView v;
   v.ready = false;
   SSignal cands[];
   SSignal chosen;
   chosen.decision = GS_WAIT;
   COpportunityScorer sc;
   Check(sc.Decide(v, cands, chosen) == GS_WAIT, "scorer defaults to WAIT");

   SGsConfig c;
   string e, u, why;
   CConfigLoader::FromText(BaseConfig("true", ""), c, e, u);
   CGuardrails g;
   Check(!g.CanOpenNew(c, why), "phase1 guardrails block entries");

   CRiskManager r;
   SSymbolSpec s;
   double vol;
   Check(!r.Approve(chosen, s, c, vol, why) && vol == 0.0, "phase1 risk refuses");
  }

void OnStart()
  {
   TestConfig();
   TestServerTime();
   TestPhase1Safety();
   PrintFormat("GoldScalper tests: %d passed, %d failed", g_pass, g_fail);
  }
