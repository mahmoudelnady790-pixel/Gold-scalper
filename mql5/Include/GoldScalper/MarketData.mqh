//+------------------------------------------------------------------+
//| MarketData.mqh - tick and bar access (Phase 2 adds tick buffers)  |
//+------------------------------------------------------------------+
#ifndef GS_MARKETDATA_MQH
#define GS_MARKETDATA_MQH

class CMarketData
  {
private:
   string            m_symbol;
   MqlTick           m_last;
   bool              m_hasTick;
   datetime          m_lastBar[4];   // M1, M15, H1, H4

   int               TfIndex(const ENUM_TIMEFRAMES tf) const
     {
      if(tf == PERIOD_M1)  return 0;
      if(tf == PERIOD_M15) return 1;
      if(tf == PERIOD_H1)  return 2;
      if(tf == PERIOD_H4)  return 3;
      return -1;
     }

public:
                     CMarketData(void) : m_symbol(""), m_hasTick(false) { ArrayInitialize(m_lastBar, 0); }

   bool              Init(const string symbol) { m_symbol = symbol; return SymbolSelect(symbol, true); }

   bool              OnTick(void)
     {
      m_hasTick = SymbolInfoTick(m_symbol, m_last);
      return m_hasTick;
     }

   bool              HasTick(void) const { return m_hasTick; }
   double            Bid(void) const { return m_last.bid; }
   double            Ask(void) const { return m_last.ask; }
   double            SpreadPoints(void) const
     {
      double pt = SymbolInfoDouble(m_symbol, SYMBOL_POINT);
      return (pt > 0 && m_hasTick) ? (m_last.ask - m_last.bid) / pt : 0.0;
     }

   // True once per new bar of tf (M1, M15, H1, H4 only).
   bool              IsNewBar(const ENUM_TIMEFRAMES tf)
     {
      int i = TfIndex(tf);
      if(i < 0) return false;
      datetime t = iTime(m_symbol, tf, 0);
      if(t == 0 || t == m_lastBar[i]) return false;
      m_lastBar[i] = t;
      return true;
     }
  };

#endif
