//+------------------------------------------------------------------+
//| Config.mqh - flat JSON config loader and validator (ADR-0004)     |
//| Mirrors python/gold_scalper/config.py. 0 or "" = not decided yet; |
//| trading is refused until every limit is decided.                  |
//+------------------------------------------------------------------+
#ifndef GS_CONFIG_MQH
#define GS_CONFIG_MQH

#define GS_HARD_MAX_RISK_PCT 10.0  // D2 revised 2026-12-14

//--- minimal parser for a flat JSON object: {"KEY": value, ...}
class CFlatJson
  {
private:
   string            m_keys[];
   string            m_vals[];   // raw value; strings without quotes
   bool              m_isStr[];

   static bool       IsWs(const ushort c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; }

public:
   int               Count(void) const { return ArraySize(m_keys); }
   string            KeyAt(const int i) const { return m_keys[i]; }

   bool              Parse(const string text, string &err)
     {
      ArrayResize(m_keys, 0);
      ArrayResize(m_vals, 0);
      ArrayResize(m_isStr, 0);
      int n = StringLen(text);
      int p = 0;
      while(p < n && IsWs(StringGetCharacter(text, p))) p++;
      if(p >= n || StringGetCharacter(text, p) != '{') { err = "expected '{'"; return false; }
      p++;
      while(true)
        {
         while(p < n && IsWs(StringGetCharacter(text, p))) p++;
         if(p >= n) { err = "unexpected end"; return false; }
         ushort c = StringGetCharacter(text, p);
         if(c == '}') break;
         if(c != '"') { err = StringFormat("expected key at %d", p); return false; }
         int ks = ++p;
         while(p < n && StringGetCharacter(text, p) != '"') p++;
         if(p >= n) { err = "unterminated key"; return false; }
         string key = StringSubstr(text, ks, p - ks);
         p++;
         while(p < n && IsWs(StringGetCharacter(text, p))) p++;
         if(p >= n || StringGetCharacter(text, p) != ':') { err = "expected ':' after " + key; return false; }
         p++;
         while(p < n && IsWs(StringGetCharacter(text, p))) p++;
         if(p >= n) { err = "missing value for " + key; return false; }
         string val;
         bool isStr = false;
         c = StringGetCharacter(text, p);
         if(c == '{' || c == '[') { err = "nested values not allowed: " + key; return false; }
         if(c == '"')
           {
            int vs = ++p;
            while(p < n && StringGetCharacter(text, p) != '"') p++;
            if(p >= n) { err = "unterminated string for " + key; return false; }
            val = StringSubstr(text, vs, p - vs);
            isStr = true;
            p++;
           }
         else
           {
            int vs = p;
            while(p < n)
              {
               ushort d = StringGetCharacter(text, p);
               if(d == ',' || d == '}' || IsWs(d)) break;
               p++;
              }
            val = StringSubstr(text, vs, p - vs);
           }
         int k = ArraySize(m_keys);
         ArrayResize(m_keys, k + 1);
         ArrayResize(m_vals, k + 1);
         ArrayResize(m_isStr, k + 1);
         m_keys[k] = key;
         m_vals[k] = val;
         m_isStr[k] = isStr;
         while(p < n && IsWs(StringGetCharacter(text, p))) p++;
         if(p >= n) { err = "unexpected end after " + key; return false; }
         c = StringGetCharacter(text, p);
         if(c == ',') { p++; continue; }
         if(c == '}') break;
         err = "expected ',' or '}' after " + key;
         return false;
        }
      return true;
     }

   int               Find(const string key) const
     {
      for(int i = 0; i < ArraySize(m_keys); i++)
         if(m_keys[i] == key) return i;
      return -1;
     }

   bool              GetString(const string key, string &out) const
     {
      int i = Find(key);
      if(i < 0 || !m_isStr[i]) return false;
      out = m_vals[i];
      return true;
     }

   bool              GetBool(const string key, bool &out) const
     {
      int i = Find(key);
      if(i < 0 || m_isStr[i]) return false;
      if(m_vals[i] == "true")  { out = true;  return true; }
      if(m_vals[i] == "false") { out = false; return true; }
      return false;
     }

   bool              GetDouble(const string key, double &out) const
     {
      int i = Find(key);
      if(i < 0 || m_isStr[i] || m_vals[i] == "true" || m_vals[i] == "false" || m_vals[i] == "") return false;
      out = StringToDouble(m_vals[i]);
      return true;
     }

   bool              GetLong(const string key, long &out) const
     {
      double d;
      if(!GetDouble(key, d)) return false;
      if(d != MathFloor(d)) return false;
      out = (long)d;
      return true;
     }
  };

//--- typed config
struct SGsConfig
  {
   bool              tradingEnabled;
   string            symbol;
   long              magic;
   double            riskPct;
   double            maxRiskPct;
   long              maxOpenPositions;
   long              maxDailyTrades;
   double            dailyTargetUsd;
   double            dailyMaxLossUsd;
   double            weeklyMaxLossUsd;
   long              maxConsecutiveLosses;
   long              lossCooldownMinutes;
   string            targetClosePolicy;
   string            sessionLondon;
   string            sessionNewYork;
   long              newsBlackoutBefore;
   long              newsBlackoutAfter;
   long              maxSpreadPoints;
  };

class CConfigLoader
  {
private:
   static bool       ValidSession(const string s)
     {
      if(s == "") return true;
      if(StringLen(s) != 11 || StringGetCharacter(s, 2) != ':' || StringGetCharacter(s, 5) != '-' || StringGetCharacter(s, 8) != ':')
         return false;
      int h1 = (int)StringToInteger(StringSubstr(s, 0, 2)), m1 = (int)StringToInteger(StringSubstr(s, 3, 2));
      int h2 = (int)StringToInteger(StringSubstr(s, 6, 2)), m2 = (int)StringToInteger(StringSubstr(s, 9, 2));
      return h1 >= 0 && h1 < 24 && m1 >= 0 && m1 < 60 && h2 >= 0 && h2 < 24 && m2 >= 0 && m2 < 60;
     }

   static void       Add(string &list, const string item) { list += (list == "" ? "" : ", ") + item; }

public:
   //--- parse + validate text. errors and undecided are comma-separated lists.
   static bool       FromText(const string text, SGsConfig &cfg, string &errors, string &undecided)
     {
      errors = "";
      undecided = "";
      CFlatJson j;
      string perr;
      if(!j.Parse(text, perr)) { errors = "parse: " + perr; return false; }

      string known[] = {"TRADING_ENABLED", "SYMBOL", "MAGIC_NUMBER", "RISK_PER_TRADE_PCT", "MAX_RISK_PER_TRADE_PCT",
                        "MAX_OPEN_POSITIONS", "MAX_DAILY_TRADES", "DAILY_PROFIT_TARGET_USD", "DAILY_MAX_LOSS_USD",
                        "WEEKLY_MAX_LOSS_USD", "MAX_CONSECUTIVE_LOSSES", "LOSS_COOLDOWN_MINUTES", "TARGET_CLOSE_POLICY",
                        "SESSION_LONDON", "SESSION_NEWYORK", "NEWS_BLACKOUT_MINUTES_BEFORE", "NEWS_BLACKOUT_MINUTES_AFTER",
                        "MAX_SPREAD_POINTS"
                       };
      for(int i = 0; i < j.Count(); i++)
        {
         bool found = false;
         for(int k = 0; k < ArraySize(known); k++)
            if(known[k] == j.KeyAt(i)) { found = true; break; }
         if(!found) Add(errors, "unknown key " + j.KeyAt(i));
        }

      if(!j.GetBool("TRADING_ENABLED", cfg.tradingEnabled))            Add(errors, "TRADING_ENABLED");
      if(!j.GetString("SYMBOL", cfg.symbol))                            Add(errors, "SYMBOL");
      if(!j.GetLong("MAGIC_NUMBER", cfg.magic))                         Add(errors, "MAGIC_NUMBER");
      if(!j.GetDouble("RISK_PER_TRADE_PCT", cfg.riskPct))               Add(errors, "RISK_PER_TRADE_PCT");
      if(!j.GetDouble("MAX_RISK_PER_TRADE_PCT", cfg.maxRiskPct))        Add(errors, "MAX_RISK_PER_TRADE_PCT");
      if(!j.GetLong("MAX_OPEN_POSITIONS", cfg.maxOpenPositions))        Add(errors, "MAX_OPEN_POSITIONS");
      if(!j.GetLong("MAX_DAILY_TRADES", cfg.maxDailyTrades))            Add(errors, "MAX_DAILY_TRADES");
      if(!j.GetDouble("DAILY_PROFIT_TARGET_USD", cfg.dailyTargetUsd))   Add(errors, "DAILY_PROFIT_TARGET_USD");
      if(!j.GetDouble("DAILY_MAX_LOSS_USD", cfg.dailyMaxLossUsd))       Add(errors, "DAILY_MAX_LOSS_USD");
      if(!j.GetDouble("WEEKLY_MAX_LOSS_USD", cfg.weeklyMaxLossUsd))     Add(errors, "WEEKLY_MAX_LOSS_USD");
      if(!j.GetLong("MAX_CONSECUTIVE_LOSSES", cfg.maxConsecutiveLosses)) Add(errors, "MAX_CONSECUTIVE_LOSSES");
      if(!j.GetLong("LOSS_COOLDOWN_MINUTES", cfg.lossCooldownMinutes))  Add(errors, "LOSS_COOLDOWN_MINUTES");
      if(!j.GetString("TARGET_CLOSE_POLICY", cfg.targetClosePolicy))    Add(errors, "TARGET_CLOSE_POLICY");
      if(!j.GetString("SESSION_LONDON", cfg.sessionLondon))             Add(errors, "SESSION_LONDON");
      if(!j.GetString("SESSION_NEWYORK", cfg.sessionNewYork))           Add(errors, "SESSION_NEWYORK");
      if(!j.GetLong("NEWS_BLACKOUT_MINUTES_BEFORE", cfg.newsBlackoutBefore)) Add(errors, "NEWS_BLACKOUT_MINUTES_BEFORE");
      if(!j.GetLong("NEWS_BLACKOUT_MINUTES_AFTER", cfg.newsBlackoutAfter))   Add(errors, "NEWS_BLACKOUT_MINUTES_AFTER");
      if(!j.GetLong("MAX_SPREAD_POINTS", cfg.maxSpreadPoints))          Add(errors, "MAX_SPREAD_POINTS");
      if(errors != "") { errors = "missing or wrong type: " + errors; return false; }

      if(!(cfg.maxRiskPct > 0 && cfg.maxRiskPct <= GS_HARD_MAX_RISK_PCT)) Add(errors, "MAX_RISK_PER_TRADE_PCT out of (0,10]");
      if(!(cfg.riskPct > 0 && cfg.riskPct <= cfg.maxRiskPct))            Add(errors, "RISK_PER_TRADE_PCT out of (0,MAX]");
      if(cfg.maxOpenPositions != 1)                                       Add(errors, "MAX_OPEN_POSITIONS must be 1 (D5)");
      if(cfg.targetClosePolicy != "close_all_bot_positions")              Add(errors, "TARGET_CLOSE_POLICY");
      if(!ValidSession(cfg.sessionLondon))                                Add(errors, "SESSION_LONDON format");
      if(!ValidSession(cfg.sessionNewYork))                               Add(errors, "SESSION_NEWYORK format");
      if(cfg.magic < 0 || cfg.maxDailyTrades < 0 || cfg.dailyTargetUsd < 0 || cfg.dailyMaxLossUsd < 0 ||
         cfg.weeklyMaxLossUsd < 0 || cfg.maxConsecutiveLosses < 0 || cfg.lossCooldownMinutes < 0 ||
         cfg.newsBlackoutBefore < 0 || cfg.newsBlackoutAfter < 0 || cfg.maxSpreadPoints < 0)
         Add(errors, "negative values not allowed");

      if(cfg.symbol == "")               Add(undecided, "SYMBOL");
      if(cfg.magic == 0)                 Add(undecided, "MAGIC_NUMBER");
      if(cfg.maxDailyTrades == 0)        Add(undecided, "MAX_DAILY_TRADES");
      if(cfg.dailyTargetUsd == 0)        Add(undecided, "DAILY_PROFIT_TARGET_USD");
      if(cfg.dailyMaxLossUsd == 0)       Add(undecided, "DAILY_MAX_LOSS_USD");
      if(cfg.weeklyMaxLossUsd == 0)      Add(undecided, "WEEKLY_MAX_LOSS_USD");
      if(cfg.maxConsecutiveLosses == 0)  Add(undecided, "MAX_CONSECUTIVE_LOSSES");
      if(cfg.lossCooldownMinutes == 0)   Add(undecided, "LOSS_COOLDOWN_MINUTES");
      if(cfg.sessionLondon == "")        Add(undecided, "SESSION_LONDON");
      if(cfg.sessionNewYork == "")       Add(undecided, "SESSION_NEWYORK");
      if(cfg.newsBlackoutBefore == 0)    Add(undecided, "NEWS_BLACKOUT_MINUTES_BEFORE");
      if(cfg.newsBlackoutAfter == 0)     Add(undecided, "NEWS_BLACKOUT_MINUTES_AFTER");
      if(cfg.maxSpreadPoints == 0)       Add(undecided, "MAX_SPREAD_POINTS");
      if(cfg.tradingEnabled && undecided != "")
         Add(errors, "TRADING_ENABLED=true but not decided yet: " + undecided);

      return errors == "";
     }

   //--- read MQL5/Files/<path> as UTF-8 text
   static bool       ReadFile(const string path, string &text, string &err)
     {
      int h = FileOpen(path, FILE_READ | FILE_TXT | FILE_SHARE_READ, 0, CP_UTF8);
      if(h == INVALID_HANDLE) { err = StringFormat("cannot open %s (error %d)", path, GetLastError()); return false; }
      text = "";
      while(!FileIsEnding(h))
         text += FileReadString(h) + "\n";
      FileClose(h);
      return true;
     }

   static bool       Load(const string path, SGsConfig &cfg, string &errors, string &undecided)
     {
      string text, err;
      if(!ReadFile(path, text, err)) { errors = err; undecided = ""; return false; }
      return FromText(text, cfg, errors, undecided);
     }
  };

#endif
