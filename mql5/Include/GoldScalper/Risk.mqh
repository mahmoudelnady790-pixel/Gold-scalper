//+------------------------------------------------------------------+
//| Risk.mqh - position sizing and risk veto (Phase 6)                |
//| Volume = f(balance, risk %, stop distance, tick value) ONLY.      |
//| It must never depend on previous losses (R4).                     |
//+------------------------------------------------------------------+
#ifndef GS_RISK_MQH
#define GS_RISK_MQH

#include "Types.mqh"
#include "Config.mqh"
#include "SymbolSpec.mqh"

class CRiskManager
  {
public:
   // Returns true with volume set when the trade fits the risk budget including costs.
   // Phase 1: always refuses.
   bool              Approve(const SSignal &sig, const SSymbolSpec &spec, const SGsConfig &cfg,
                             double &volume, string &reason)
     {
      volume = 0.0;
      reason = "phase1: risk manager not implemented";
      return false;
     }
  };

#endif
