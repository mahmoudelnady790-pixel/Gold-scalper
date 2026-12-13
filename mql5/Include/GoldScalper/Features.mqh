//+------------------------------------------------------------------+
//| Features.mqh - incremental indicators (Phase 3)                   |
//+------------------------------------------------------------------+
#ifndef GS_FEATURES_MQH
#define GS_FEATURES_MQH

#include "MarketData.mqh"

class CFeatures
  {
public:
   // Update only what changed: per tick for tick features, per closed bar for bar features.
   void              OnTick(CMarketData &md) { }
   void              OnNewBar(CMarketData &md, const ENUM_TIMEFRAMES tf) { }
   bool              Ready(void) const { return false; }   // Phase 1: never ready
  };

#endif
