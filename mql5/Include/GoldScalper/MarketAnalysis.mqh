//+------------------------------------------------------------------+
//| MarketAnalysis.mqh - regime, trend, structure, liquidity (Phase 3)|
//+------------------------------------------------------------------+
#ifndef GS_MARKETANALYSIS_MQH
#define GS_MARKETANALYSIS_MQH

#include "Types.mqh"
#include "Features.mqh"

class CMarketAnalysis
  {
public:
   // Fills view. Returns false while analysis is not available; callers must then WAIT.
   bool              Evaluate(CFeatures &f, SMarketView &view)
     {
      view.ready = false;
      view.regime = GS_REGIME_UNKNOWN;
      return false;
     }
  };

#endif
