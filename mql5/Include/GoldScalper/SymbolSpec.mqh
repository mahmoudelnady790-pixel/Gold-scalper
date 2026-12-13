//+------------------------------------------------------------------+
//| SymbolSpec.mqh - read broker symbol and account specs (no guess) |
//+------------------------------------------------------------------+
#ifndef GS_SYMBOLSPEC_MQH
#define GS_SYMBOLSPEC_MQH

struct SSymbolSpec
  {
   string            symbol;
   int               digits;
   double            point;
   double            contractSize;
   double            tickSize;
   double            tickValue;
   double            volumeMin;
   double            volumeStep;
   double            volumeMax;
   long              stopsLevelPts;
   long              freezeLevelPts;
   long              spreadPts;
   bool              spreadFloat;
   double            swapLong;
   double            swapShort;
   long              swapRollover3Days;
   double            marginForMinVolume;
   // account
   string            company;
   string            server;
   long              leverage;
   string            accountMode;     // demo / contest / real
   string            marginMode;      // netting / exchange / hedging
   string            currency;
   int               serverOffsetHours;
  };

class CSymbolSpecReader
  {
public:
   static bool       IsRealAccount(void)
     {
      return (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL;
     }

   // Broker server UTC offset in whole hours. Reliable only while quotes are live.
   static int        ServerOffsetHours(void)
     {
      long diff = (long)TimeTradeServer() - (long)TimeGMT();
      return (int)MathRound((double)diff / 3600.0);
     }

   static bool       Read(const string symbol, SSymbolSpec &s, string &err)
     {
      if(!SymbolSelect(symbol, true)) { err = "symbol not available: " + symbol; return false; }
      s.symbol            = symbol;
      s.digits            = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
      s.point             = SymbolInfoDouble(symbol, SYMBOL_POINT);
      s.contractSize      = SymbolInfoDouble(symbol, SYMBOL_TRADE_CONTRACT_SIZE);
      s.tickSize          = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
      s.tickValue         = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
      s.volumeMin         = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
      s.volumeStep        = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
      s.volumeMax         = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
      s.stopsLevelPts     = SymbolInfoInteger(symbol, SYMBOL_TRADE_STOPS_LEVEL);
      s.freezeLevelPts    = SymbolInfoInteger(symbol, SYMBOL_TRADE_FREEZE_LEVEL);
      s.spreadPts         = SymbolInfoInteger(symbol, SYMBOL_SPREAD);
      s.spreadFloat       = (bool)SymbolInfoInteger(symbol, SYMBOL_SPREAD_FLOAT);
      s.swapLong          = SymbolInfoDouble(symbol, SYMBOL_SWAP_LONG);
      s.swapShort         = SymbolInfoDouble(symbol, SYMBOL_SWAP_SHORT);
      s.swapRollover3Days = SymbolInfoInteger(symbol, SYMBOL_SWAP_ROLLOVER3DAYS);

      s.marginForMinVolume = 0.0;
      double ask = SymbolInfoDouble(symbol, SYMBOL_ASK);
      if(ask > 0)
        {
         double m = 0.0;
         if(OrderCalcMargin(ORDER_TYPE_BUY, symbol, s.volumeMin, ask, m))
            s.marginForMinVolume = m;
        }

      s.company  = AccountInfoString(ACCOUNT_COMPANY);
      s.server   = AccountInfoString(ACCOUNT_SERVER);
      s.currency = AccountInfoString(ACCOUNT_CURRENCY);
      s.leverage = AccountInfoInteger(ACCOUNT_LEVERAGE);
      ENUM_ACCOUNT_TRADE_MODE tm = (ENUM_ACCOUNT_TRADE_MODE)AccountInfoInteger(ACCOUNT_TRADE_MODE);
      s.accountMode = (tm == ACCOUNT_TRADE_MODE_DEMO ? "demo" : (tm == ACCOUNT_TRADE_MODE_CONTEST ? "contest" : "real"));
      ENUM_ACCOUNT_MARGIN_MODE mm = (ENUM_ACCOUNT_MARGIN_MODE)AccountInfoInteger(ACCOUNT_MARGIN_MODE);
      s.marginMode = (mm == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING ? "hedging" : (mm == ACCOUNT_MARGIN_MODE_RETAIL_NETTING ? "netting" : "exchange"));
      s.serverOffsetHours = ServerOffsetHours();

      if(s.contractSize <= 0 || s.tickSize <= 0 || s.tickValue <= 0 || s.volumeMin <= 0 || s.volumeStep <= 0)
        {
         err = "broker returned incomplete specs (contract/tick/volume is zero)";
         return false;
        }
      return true;
     }

   static string     ToJson(const SSymbolSpec &s)
     {
      string j = "{\n";
      j += StringFormat("  \"symbol\": \"%s\",\n", s.symbol);
      j += StringFormat("  \"digits\": %d,\n  \"point\": %.10g,\n", s.digits, s.point);
      j += StringFormat("  \"contract_size\": %.10g,\n  \"tick_size\": %.10g,\n  \"tick_value\": %.10g,\n", s.contractSize, s.tickSize, s.tickValue);
      j += StringFormat("  \"volume_min\": %.10g,\n  \"volume_step\": %.10g,\n  \"volume_max\": %.10g,\n", s.volumeMin, s.volumeStep, s.volumeMax);
      j += StringFormat("  \"stops_level_points\": %I64d,\n  \"freeze_level_points\": %I64d,\n", s.stopsLevelPts, s.freezeLevelPts);
      j += StringFormat("  \"spread_points_now\": %I64d,\n  \"spread_floating\": %s,\n", s.spreadPts, s.spreadFloat ? "true" : "false");
      j += StringFormat("  \"swap_long\": %.10g,\n  \"swap_short\": %.10g,\n  \"swap_rollover3days\": %I64d,\n", s.swapLong, s.swapShort, s.swapRollover3Days);
      j += StringFormat("  \"margin_for_min_volume\": %.10g,\n", s.marginForMinVolume);
      j += StringFormat("  \"company\": \"%s\",\n  \"server\": \"%s\",\n  \"currency\": \"%s\",\n", s.company, s.server, s.currency);
      j += StringFormat("  \"leverage\": %I64d,\n  \"account_mode\": \"%s\",\n  \"margin_mode\": \"%s\",\n", s.leverage, s.accountMode, s.marginMode);
      j += StringFormat("  \"server_offset_hours\": %d\n", s.serverOffsetHours);
      j += "}\n";
      return j;
     }
  };

#endif
