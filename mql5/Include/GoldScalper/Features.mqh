//+------------------------------------------------------------------+
//| Features.mqh - feeds closed bars and ticks into the analysis      |
//| (Phase 3). Bar features change only when a bar closes; ticks only |
//| update the tick-flow stats. Twin of features/ticks.py.            |
//+------------------------------------------------------------------+
#ifndef GS_FEATURES_MQH
#define GS_FEATURES_MQH

#include "MarketData.mqh"
#include "MarketAnalysis.mqh"

// Ticks per minute over the last 60 s and bid up/down imbalance over the last n bid changes.
class CTickStats
  {
private:
   long              m_times[];
   int               m_head, m_tail;
   int               m_moves[];
   int               m_n, m_movePos, m_moveCount, m_moveSum;
   double            m_prevBid;
   long              m_windowMs;
public:
                     CTickStats(void) { Init(100, 60000); }
   void              Init(const int n, const long windowMs)
     {
      m_n = n; m_windowMs = windowMs;
      ArrayResize(m_times, 0); m_head = 0; m_tail = 0;
      ArrayResize(m_moves, n); ArrayInitialize(m_moves, 0);
      m_movePos = 0; m_moveCount = 0; m_moveSum = 0; m_prevBid = 0;
     }
   void              Update(const long timeMsc, const double bid)
     {
      if(m_tail >= ArraySize(m_times))
        {
         // compact, then grow
         int live = m_tail - m_head;
         for(int i = 0; i < live; i++) m_times[i] = m_times[m_head + i];
         m_head = 0; m_tail = live;
         if(m_tail >= ArraySize(m_times)) ArrayResize(m_times, MathMax(256, 2 * ArraySize(m_times)));
        }
      m_times[m_tail++] = timeMsc;
      while(m_head < m_tail && m_times[m_head] <= timeMsc - m_windowMs) m_head++;

      if(m_prevBid != 0 && bid != m_prevBid)
        {
         int mv = bid > m_prevBid ? 1 : -1;
         if(m_moveCount == m_n) m_moveSum -= m_moves[m_movePos];
         else m_moveCount++;
         m_moves[m_movePos] = mv;
         m_moveSum += mv;
         m_movePos = (m_movePos + 1) % m_n;
        }
      m_prevBid = bid;
     }
   int               RatePerMin(void) const { return m_tail - m_head; }
   double            Imbalance(void) const { return m_moveCount > 0 ? (double)m_moveSum / m_moveCount : 0.0; }
  };

class CFeatures
  {
private:
   string            m_symbol;
   CMarketAnalysis  *m_a;
   CTickStats        m_ticks;
   bool              m_warm;

   bool              Feed(const ENUM_TIMEFRAMES tf, const int count)
     {
      MqlRates r[];
      ArraySetAsSeries(r, false);
      // start at shift 1: only closed bars, oldest first
      int got = CopyRates(m_symbol, tf, 1, count, r);
      if(got <= 0) return false;
      for(int i = 0; i < got; i++) Push(tf, r[i]);
      return true;
     }
   void              Push(const ENUM_TIMEFRAMES tf, const MqlRates &b)
     {
      if(tf == PERIOD_M1)       m_a.UpdateM1(b.time, b.open, b.high, b.low, b.close);
      else if(tf == PERIOD_M15) m_a.UpdateM15(b.time, b.open, b.high, b.low, b.close);
      else if(tf == PERIOD_H1)  m_a.UpdateH1(b.time, b.open, b.high, b.low, b.close);
      else if(tf == PERIOD_H4)  m_a.UpdateH4(b.time, b.open, b.high, b.low, b.close);
     }

public:
                     CFeatures(void) : m_symbol(""), m_a(NULL), m_warm(false) { }

   // Warm-up from history. Bars per timeframe cover the slowest indicator several times over.
   bool              Init(const string symbol, CMarketAnalysis *analysis)
     {
      m_symbol = symbol;
      m_a = analysis;
      m_warm = Feed(PERIOD_H4, 300) && Feed(PERIOD_H1, 300) && Feed(PERIOD_M15, 500) && Feed(PERIOD_M1, 300);
      return m_warm;
     }

   void              OnTick(CMarketData &md)
     {
      MqlTick t;
      if(SymbolInfoTick(m_symbol, t)) m_ticks.Update(t.time_msc, t.bid);
     }

   // Call after md.IsNewBar(tf) returned true: pushes the bar that just closed.
   void              OnNewBar(CMarketData &md, const ENUM_TIMEFRAMES tf)
     {
      if(m_a == NULL || !m_warm) return;
      MqlRates r[];
      if(CopyRates(m_symbol, tf, 1, 1, r) == 1) Push(tf, r[0]);
     }

   bool              Ready(void) const { return m_warm; }
   int               TickRate(void) const { return m_ticks.RatePerMin(); }
   double            TickImbalance(void) const { return m_ticks.Imbalance(); }
  };

#endif
