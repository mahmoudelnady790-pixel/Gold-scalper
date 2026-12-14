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
#include <GoldScalper/MarketAnalysis.mqh>
#include <GoldScalper/Features.mqh>
#include <GoldScalper/News.mqh>

#define GS_FIX_DIR "GoldScalper\\fixtures\\"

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

//--- Phase 3 -----------------------------------------------------------
struct SBar { datetime t; double o, h, l, c; };

bool ReadLines(const string file, string &lines[])
  {
   int h = FileOpen(file, FILE_READ | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return false;
   ArrayResize(lines, 0);
   while(!FileIsEnding(h))
     {
      string s = FileReadString(h);
      StringTrimRight(s);
      if(s == "") continue;
      int n = ArraySize(lines);
      ArrayResize(lines, n + 1);
      lines[n] = s;
     }
   FileClose(h);
   return true;
  }

bool ReadBars(const string file, SBar &bars[])
  {
   string lines[];
   if(!ReadLines(file, lines)) return false;
   ArrayResize(bars, ArraySize(lines) - 1);
   for(int i = 1; i < ArraySize(lines); i++)
     {
      string f[];
      StringSplit(lines[i], ';', f);
      bars[i - 1].t = StringToTime(f[0]);
      bars[i - 1].o = StringToDouble(f[1]);
      bars[i - 1].h = StringToDouble(f[2]);
      bars[i - 1].l = StringToDouble(f[3]);
      bars[i - 1].c = StringToDouble(f[4]);
     }
   return true;
  }

bool Near(const double mine, const string expected)
  {
   if(expected == "") return mine == EMPTY_VALUE;
   if(mine == EMPTY_VALUE) return false;
   return MathAbs(mine - StringToDouble(expected)) < 1e-6;
  }

// Replays the fixture exactly like python/gold_scalper/features/driver.py and compares every M15 view.
void TestParity()
  {
   SBar m15[], h1[], h4[];
   string exp[];
   if(!ReadBars(GS_FIX_DIR + "parity_m15.csv", m15) || !ReadBars(GS_FIX_DIR + "parity_h1.csv", h1) ||
      !ReadBars(GS_FIX_DIR + "parity_h4.csv", h4) || !ReadLines(GS_FIX_DIR + "parity_expected.csv", exp))
     {
      Check(false, "parity fixtures missing in MQL5/Files/" + GS_FIX_DIR);
      return;
     }
   CMarketAnalysis a;
   // streams: 0=H4, 1=H1, 2=M15, 3=M1 (the M15 bars, closing 1 minute after open)
   int idx[4] = {0, 0, 0, 0};
   int step[4] = {14400, 3600, 900, 60};
   int row = 1, bad = 0;
   string firstBad = "";
   while(true)
     {
      int best = -1;
      datetime bestT = 0;
      for(int s = 0; s < 4; s++)
        {
         int n = (s == 0 ? ArraySize(h4) : s == 1 ? ArraySize(h1) : ArraySize(m15));
         if(idx[s] >= n) continue;
         datetime open = (s == 0 ? h4[idx[s]].t : s == 1 ? h1[idx[s]].t : m15[idx[s]].t);
         datetime ct = open + step[s];
         if(best < 0 || ct < bestT) { best = s; bestT = ct; }
        }
      if(best < 0) break;
      int i = idx[best]++;
      if(best == 0) a.UpdateH4(h4[i].t, h4[i].o, h4[i].h, h4[i].l, h4[i].c);
      else if(best == 1) a.UpdateH1(h1[i].t, h1[i].o, h1[i].h, h1[i].l, h1[i].c);
      else if(best == 3) a.UpdateM1(m15[i].t, m15[i].o, m15[i].h, m15[i].l, m15[i].c);
      else
        {
         a.UpdateM15(m15[i].t, m15[i].o, m15[i].h, m15[i].l, m15[i].c);
         SMarketView v;
         a.View(bestT, m15[i].c, 0, 0, "", "", false, 0, 0, v);
         if(row >= ArraySize(exp)) { bad++; break; }
         string f[];
         StringSplit(exp[row], ';', f);
         // regime;h1;h4;adx;atrM1;atrM15;vol;rsiM1;rsiM15;struct;swH;swL;pdh;pdl;asH;asL;sweep;level;res;sup
         bool ok = ArraySize(f) >= 21 && StringToTime(f[0]) == bestT &&
                   (int)StringToInteger(f[1]) == (int)v.regime && (int)StringToInteger(f[2]) == v.trendDirH1 &&
                   (int)StringToInteger(f[3]) == v.trendDirH4 && Near(v.adxH1, f[4]) && Near(v.atrM1, f[5]) &&
                   Near(v.atrM15, f[6]) && Near(v.volRatio, f[7]) && Near(v.rsiM1, f[8]) && Near(v.rsiM15, f[9]) &&
                   (int)StringToInteger(f[10]) == v.structure && Near(v.swingHigh, f[11]) && Near(v.swingLow, f[12]) &&
                   Near(v.prevDayHigh, f[13]) && Near(v.prevDayLow, f[14]) && Near(v.asianHigh, f[15]) &&
                   Near(v.asianLow, f[16]) && (int)StringToInteger(f[17]) == v.sweepDir && f[18] == v.sweepLevel &&
                   Near(v.resistance, f[19]) && Near(v.support, f[20]);
         if(!ok)
           {
            bad++;
            if(firstBad == "") firstBad = "row " + IntegerToString(row) + " expected " + exp[row];
           }
         row++;
        }
     }
   if(firstBad != "") Print("parity first mismatch: ", firstBad);
   Check(bad == 0 && row == ArraySize(exp), StringFormat("Python/MQL5 parity on %d M15 views (%d mismatches)", row - 1, bad));
  }

void TestIndicators()
  {
   CEma e; e.Init(3);
   e.Update(1); e.Update(2);
   Check(!GsReady(e.Value()), "EMA not ready before n inputs");
   e.Update(3);
   Check(MathAbs(e.Value() - 2.0) < 1e-12, "EMA seeded with SMA");
   e.Update(6);
   Check(MathAbs(e.Value() - 4.0) < 1e-12, "EMA step");

   CRollingMedian m; m.Init(4);
   m.Update(5); m.Update(1); m.Update(3); m.Update(10);
   Check(MathAbs(m.Value() - 4.0) < 1e-12, "rolling median even window");

   CSwings s; s.Init(2);
   double hs[] = {1, 2, 5, 2};
   for(int i = 0; i < 4; i++) s.Update(hs[i], hs[i] - 1);
   Check(!GsReady(s.lastHigh), "swing not confirmed early (no look-ahead)");
   s.Update(1, 0);
   Check(s.lastHigh == 5, "swing confirmed after k bars");

   CTickStats t; t.Init(4, 60000);
   double bids[] = {1.0, 1.1, 1.2, 1.2, 1.1, 1.3};
   for(int i = 0; i < 6; i++) t.Update(i * 1000, bids[i]);
   Check(t.RatePerMin() == 6 && MathAbs(t.Imbalance() - 0.5) < 1e-12, "tick rate and imbalance");
   t.Update(70000, 1.3);
   Check(t.RatePerMin() == 1, "old ticks leave the 60 s window");
  }

void TestNewsSafeDefault()
  {
   CNewsFilter n;   // nothing loaded
   Check(!n.InBlackout(TimeCurrent(), 0, 0), "news windows 0 = no blackout");
   Check(n.InBlackout(TimeCurrent(), 15, 15), "unknown news state = blackout");
  }

void OnStart()
  {
   TestConfig();
   TestServerTime();
   TestPhase1Safety();
   TestIndicators();
   TestNewsSafeDefault();
   TestParity();
   PrintFormat("GoldScalper tests: %d passed, %d failed", g_pass, g_fail);
  }
