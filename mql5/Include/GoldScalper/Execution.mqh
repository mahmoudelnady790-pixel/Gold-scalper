//+------------------------------------------------------------------+
//| Execution.mqh - order submission (Phase 7). No OrderSend in       |
//| Phase 1. Will add: duplicate guard, retcode handling, slippage    |
//| and latency measurement, SL/TP attached to every order.           |
//+------------------------------------------------------------------+
#ifndef GS_EXECUTION_MQH
#define GS_EXECUTION_MQH

#include "Types.mqh"

class CExecutionEngine
  {
public:
   bool              Submit(const SSignal &sig, const double volume, string &reason)
     {
      reason = "phase1: execution disabled";
      return false;
     }
   void              OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &req, const MqlTradeResult &res) { }
  };

#endif
