//+------------------------------------------------------------------+
//| Strategy.mqh - strategy interface (Phase 4 implements the three   |
//| approved candidates: SessionBreakout, LiquiditySweep, MtfMomentum)|
//+------------------------------------------------------------------+
#ifndef GS_STRATEGY_MQH
#define GS_STRATEGY_MQH

#include "Types.mqh"

class CStrategyBase
  {
public:
   virtual          ~CStrategyBase(void) {}
   virtual string    Id(void) const { return "base"; }
   // Returns true and fills sig only when this strategy has a candidate. Default: none.
   virtual bool      Evaluate(const SMarketView &view, SSignal &sig) { return false; }
  };

#endif
