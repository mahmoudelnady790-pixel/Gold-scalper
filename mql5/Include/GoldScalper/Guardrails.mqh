//+------------------------------------------------------------------+
//| Guardrails.mqh - daily target, daily/weekly loss, consecutive-    |
//| loss cooldown, trade cap, persisted lock (Phase 9).               |
//| The target only STOPS trading; it never changes entries or size.  |
//+------------------------------------------------------------------+
#ifndef GS_GUARDRAILS_MQH
#define GS_GUARDRAILS_MQH

#include "Types.mqh"
#include "Config.mqh"

class CGuardrails
  {
private:
   ENUM_GS_GUARD_STATE m_state;

public:
                     CGuardrails(void) : m_state(GS_DISABLED) {}
   ENUM_GS_GUARD_STATE State(void) const { return m_state; }

   // Phase 1: new entries are never allowed.
   bool              CanOpenNew(const SGsConfig &cfg, string &reason)
     {
      reason = "phase1: guardrails not implemented, entries blocked";
      return false;
     }
  };

#endif
