//+------------------------------------------------------------------+
//| PositionManager.mqh - BE, trailing, exits (Phase 8)               |
//+------------------------------------------------------------------+
#ifndef GS_POSITIONMANAGER_MQH
#define GS_POSITIONMANAGER_MQH

#include "Types.mqh"

class CPositionManager
  {
public:
   void              Manage(const SMarketView &view) { }
   int               OpenBotPositions(const string symbol, const long magic) const
     {
      int n = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
        {
         ulong ticket = PositionGetTicket(i);
         if(ticket == 0) continue;
         if(PositionGetString(POSITION_SYMBOL) == symbol && PositionGetInteger(POSITION_MAGIC) == magic)
            n++;
        }
      return n;
     }
  };

#endif
