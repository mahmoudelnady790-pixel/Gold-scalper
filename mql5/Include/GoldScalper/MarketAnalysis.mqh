//+------------------------------------------------------------------+
//| MarketAnalysis.mqh - regime, trend, structure, liquidity, S/R,   |
//| momentum, volatility (Phase 3).                                    |
//| Twin of python/gold_scalper/features/analysis.py. Feed closed     |
//| bars in order H4, H1, M15, M1 (all server time), then call View.  |
//+------------------------------------------------------------------+
#ifndef GS_MARKETANALYSIS_MQH
#define GS_MARKETANALYSIS_MQH

#include "Types.mqh"
#include "Indicators.mqh"
#include "ServerTime.mqh"

// Starting values; Phase 4 may change them only through the experiment log (A13).
struct SAnalysisParams
  {
   int               emaFast, emaSlow, adxN, atrN, rsiN, volMedianBars, swingK, srKeep;
   double            adxTrend, volHigh, volLow;
   string            asianWindow;
  };

void GsDefaultParams(SAnalysisParams &p)
  {
   p.emaFast = 20; p.emaSlow = 50; p.adxN = 14; p.adxTrend = 25.0; p.atrN = 14; p.rsiN = 14;
   p.volMedianBars = 96; p.volHigh = 1.8; p.volLow = 0.5; p.swingK = 2; p.srKeep = 10;
   p.asianWindow = "01:00-09:00";
  }

class CTfState
  {
public:
   CEma              emaFast, emaSlow;
   CWilderAtr        atr;
   CRsi              rsi;
   double            close;
   void              Init(const SAnalysisParams &p)
     {
      emaFast.Init(p.emaFast); emaSlow.Init(p.emaSlow); atr.Init(p.atrN); rsi.Init(p.rsiN); close = EMPTY_VALUE;
     }
   void              Update(const double h, const double l, const double c)
     {
      emaFast.Update(c); emaSlow.Update(c); atr.Update(h, l, c); rsi.Update(c); close = c;
     }
   int               TrendDir(void) const
     {
      double f = emaFast.Value(), s = emaSlow.Value();
      if(!GsReady(f) || !GsReady(s)) return 0;
      if(close > f && f > s) return 1;
      if(close < f && f < s) return -1;
      return 0;
     }
  };

class CMarketAnalysis
  {
private:
   SAnalysisParams   m_p;
   CTfState          m_m1, m_m15, m_h1, m_h4;
   CAdx              m_adxH1;
   CRollingMedian    m_volMed;
   CSwings           m_swings;
   int               m_structure, m_sweepDir;
   string            m_sweepLevel;
   string            m_day, m_asianDay;
   double            m_dayHi, m_dayLo, m_prevDayHi, m_prevDayLo, m_asianHi, m_asianLo;
   double            m_highs[], m_lows[];

   void              Push(double &arr[], const double v)
     {
      int n = ArraySize(arr);
      if(n < m_p.srKeep) { ArrayResize(arr, n + 1); arr[n] = v; return; }
      for(int i = 0; i < n - 1; i++) arr[i] = arr[i + 1];
      arr[n - 1] = v;
     }
   double            AsianDone(const datetime t, const bool high) const
     {
      if(m_asianDay != CServerTime::DayKey(t) || CServerTime::InWindow(t, m_p.asianWindow)) return EMPTY_VALUE;
      return high ? m_asianHi : m_asianLo;
     }
   bool              CheckSweep(const string name, const double lvl, const int side, const double h, const double l, const double c)
     {
      if(!GsReady(lvl)) return false;
      if(side == -1 && h > lvl && c < lvl) { m_sweepDir = -1; m_sweepLevel = name; return true; }
      if(side == 1 && l < lvl && c > lvl)  { m_sweepDir = 1;  m_sweepLevel = name; return true; }
      return false;
     }

public:
                     CMarketAnalysis(void) { SAnalysisParams p; GsDefaultParams(p); Init(p); }

   void              Init(const SAnalysisParams &p)
     {
      m_p = p;
      m_m1.Init(p); m_m15.Init(p); m_h1.Init(p); m_h4.Init(p);
      m_adxH1.Init(p.adxN); m_volMed.Init(p.volMedianBars); m_swings.Init(p.swingK);
      m_structure = 0; m_sweepDir = 0; m_sweepLevel = "";
      m_day = ""; m_asianDay = "";
      m_dayHi = m_dayLo = m_prevDayHi = m_prevDayLo = m_asianHi = m_asianLo = EMPTY_VALUE;
      ArrayResize(m_highs, 0); ArrayResize(m_lows, 0);
     }

   void              UpdateM1(const datetime t, const double o, const double h, const double l, const double c) { m_m1.Update(h, l, c); }
   void              UpdateH4(const datetime t, const double o, const double h, const double l, const double c) { m_h4.Update(h, l, c); }
   void              UpdateH1(const datetime t, const double o, const double h, const double l, const double c)
     {
      m_h1.Update(h, l, c);
      m_adxH1.Update(h, l, c);
     }

   // t = bar open time (server).
   void              UpdateM15(const datetime t, const double o, const double h, const double l, const double c)
     {
      m_m15.Update(h, l, c);
      if(GsReady(m_m15.atr.Value())) m_volMed.Update(m_m15.atr.Value());

      // a new server day: yesterday's range becomes the previous-day level before this bar is judged
      string day = CServerTime::DayKey(t);
      if(m_day != day && m_day != "")
        {
         m_prevDayHi = m_dayHi; m_prevDayLo = m_dayLo;
         m_day = ""; m_dayHi = EMPTY_VALUE; m_dayLo = EMPTY_VALUE;
        }

      // sweeps against levels known before this bar
      m_sweepDir = 0; m_sweepLevel = "";
      if(!CheckSweep("prev_day_high", m_prevDayHi, -1, h, l, c))
         if(!CheckSweep("asian_high", AsianDone(t, true), -1, h, l, c))
            if(!CheckSweep("swing_high", m_swings.lastHigh, -1, h, l, c))
               if(!CheckSweep("prev_day_low", m_prevDayLo, 1, h, l, c))
                  if(!CheckSweep("asian_low", AsianDone(t, false), 1, h, l, c))
                     CheckSweep("swing_low", m_swings.lastLow, 1, h, l, c);

      if(GsReady(m_swings.lastHigh) && c > m_swings.lastHigh) m_structure = 1;
      else if(GsReady(m_swings.lastLow) && c < m_swings.lastLow) m_structure = -1;

      m_swings.Update(h, l);
      if(m_swings.newHigh) Push(m_highs, m_swings.lastHigh);
      if(m_swings.newLow)  Push(m_lows, m_swings.lastLow);

      if(m_day != day) { m_day = day; m_dayHi = h; m_dayLo = l; }
      else { m_dayHi = MathMax(m_dayHi, h); m_dayLo = MathMin(m_dayLo, l); }

      if(CServerTime::InWindow(t, m_p.asianWindow))
        {
         if(m_asianDay != day) { m_asianDay = day; m_asianHi = h; m_asianLo = l; }
         else { m_asianHi = MathMax(m_asianHi, h); m_asianLo = MathMin(m_asianLo, l); }
        }
     }

   ENUM_GS_REGIME    Regime(double &ratio) const
     {
      ratio = EMPTY_VALUE;
      double atr = m_m15.atr.Value(), med = m_volMed.Value(), adx = m_adxH1.Value();
      if(!GsReady(atr) || !GsReady(med) || !GsReady(adx) || med <= 0 || !GsReady(m_h1.emaSlow.Value()))
         return GS_REGIME_UNKNOWN;
      ratio = atr / med;
      if(ratio >= m_p.volHigh) return GS_REGIME_HIGH_VOL;
      if(ratio <= m_p.volLow)  return GS_REGIME_LOW_VOL;
      int d = m_h1.TrendDir();
      if(adx >= m_p.adxTrend && d == 1)  return GS_REGIME_TREND_UP;
      if(adx >= m_p.adxTrend && d == -1) return GS_REGIME_TREND_DN;
      return GS_REGIME_RANGE;
     }

   // Fills v. Returns v.ready; callers must WAIT when false.
   bool              View(const datetime now, const double price, const double spreadPoints, const double maxSpreadPoints,
                          const string session1, const string session2, const bool newsBlackout,
                          const int tickRate, const double tickImbalance, SMarketView &v)
     {
      double ratio;
      v.regime = Regime(ratio);
      v.volRatio = ratio;
      v.trendDirH1 = m_h1.TrendDir();
      v.trendDirH4 = m_h4.TrendDir();
      v.adxH1 = m_adxH1.Value();
      v.atrM1 = m_m1.atr.Value();
      v.atrM15 = m_m15.atr.Value();
      v.rsiM1 = m_m1.rsi.Value();
      v.rsiM15 = m_m15.rsi.Value();
      v.structure = m_structure;
      v.swingHigh = m_swings.lastHigh;
      v.swingLow = m_swings.lastLow;
      v.prevDayHigh = m_prevDayHi;
      v.prevDayLow = m_prevDayLo;
      v.asianHigh = m_asianHi;
      v.asianLow = m_asianLo;
      v.sweepDir = m_sweepDir;
      v.sweepLevel = m_sweepLevel;
      v.resistance = EMPTY_VALUE;
      v.support = EMPTY_VALUE;
      for(int i = 0; i < ArraySize(m_highs); i++)
         if(m_highs[i] > price && (!GsReady(v.resistance) || m_highs[i] < v.resistance)) v.resistance = m_highs[i];
      for(int i = 0; i < ArraySize(m_lows); i++)
         if(m_lows[i] < price && (!GsReady(v.support) || m_lows[i] > v.support)) v.support = m_lows[i];
      v.tickRatePerMin = tickRate;
      v.tickImbalance = tickImbalance;
      v.spreadPoints = spreadPoints;
      v.spreadOk = maxSpreadPoints > 0 && spreadPoints <= maxSpreadPoints;
      v.inSession = (session1 != "" && CServerTime::InWindow(now, session1)) ||
                    (session2 != "" && CServerTime::InWindow(now, session2));
      v.newsBlackout = newsBlackout;
      v.ready = v.regime != GS_REGIME_UNKNOWN && GsReady(v.atrM1) && GsReady(v.rsiM1) && GsReady(m_h4.emaSlow.Value());
      return v.ready;
     }
  };

#endif
