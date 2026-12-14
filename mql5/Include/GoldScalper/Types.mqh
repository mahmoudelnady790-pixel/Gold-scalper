//+------------------------------------------------------------------+
//| Types.mqh - shared enums and structs (Phase 1: interfaces only)   |
//+------------------------------------------------------------------+
#ifndef GS_TYPES_MQH
#define GS_TYPES_MQH

#define GS_VERSION "0.3.0-phase3"

// Four decisions the engine may return. WAIT is always the default (R6).
enum ENUM_GS_DECISION
  {
   GS_WAIT = 0,
   GS_BUY  = 1,
   GS_SELL = 2,
   GS_EXIT = 3
  };

// Guardrail state of the day/week (Phase 9 implements transitions).
enum ENUM_GS_GUARD_STATE
  {
   GS_ACTIVE         = 0,
   GS_TARGET_CLOSING = 1,
   GS_LOSS_CLOSING   = 2,
   GS_LOCKED_DAY     = 3,
   GS_LOCKED_WEEK    = 4,
   GS_COOLDOWN       = 5,
   GS_CAPPED         = 6,
   GS_DISABLED       = 7
  };

enum ENUM_GS_REGIME
  {
   GS_REGIME_UNKNOWN  = 0,
   GS_REGIME_TREND_UP = 1,
   GS_REGIME_TREND_DN = 2,
   GS_REGIME_RANGE    = 3,
   GS_REGIME_HIGH_VOL = 4,
   GS_REGIME_LOW_VOL  = 5
  };

string DecisionToString(const ENUM_GS_DECISION d)
  {
   switch(d)
     {
      case GS_BUY:  return "BUY";
      case GS_SELL: return "SELL";
      case GS_EXIT: return "EXIT";
      default:      return "WAIT";
     }
  }

// Output of the analysis layers (Phase 3). Prices are EMPTY_VALUE when unknown.
struct SMarketView
  {
   bool              ready;
   ENUM_GS_REGIME    regime;
   int               trendDirH1;      // -1, 0, +1 (close vs EMA20 vs EMA50)
   int               trendDirH4;
   double            adxH1;
   double            atrM1;
   double            atrM15;
   double            volRatio;        // ATR(M15) / median ATR(M15) over one day
   double            rsiM1;
   double            rsiM15;
   int               structure;       // +1 last close broke a swing high, -1 a swing low
   double            swingHigh;
   double            swingLow;
   double            prevDayHigh;
   double            prevDayLow;
   double            asianHigh;
   double            asianLow;
   int               sweepDir;        // last closed M15 bar: +1 swept a low and closed back above, -1 the reverse
   string            sweepLevel;
   double            resistance;      // nearest swing high above price
   double            support;         // nearest swing low below price
   int               tickRatePerMin;
   double            tickImbalance;   // -1..+1 over the last 100 bid changes
   double            spreadPoints;
   bool              spreadOk;
   bool              inSession;
   bool              newsBlackout;
  };

// A candidate trade from one strategy (Phase 4 fills it).
struct SSignal
  {
   ENUM_GS_DECISION  decision;
   string            strategyId;
   double            entry;
   double            stopLoss;
   double            takeProfit;
   double            score;
   string            reason;          // logged entry reason
  };

#endif
