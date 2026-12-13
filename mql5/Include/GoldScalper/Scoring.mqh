//+------------------------------------------------------------------+
//| Scoring.mqh - Opportunity Scoring Engine (Phase 5)                |
//+------------------------------------------------------------------+
#ifndef GS_SCORING_MQH
#define GS_SCORING_MQH

#include "Types.mqh"

class COpportunityScorer
  {
public:
   // Chooses at most one signal. Phase 1: always WAIT.
   ENUM_GS_DECISION  Decide(const SMarketView &view, SSignal &candidates[], SSignal &chosen)
     {
      chosen.decision = GS_WAIT;
      chosen.reason = "phase1: scoring not implemented";
      return GS_WAIT;
     }
  };

#endif
