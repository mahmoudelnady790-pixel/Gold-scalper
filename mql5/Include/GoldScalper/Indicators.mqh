//+------------------------------------------------------------------+
//| Indicators.mqh - streaming indicators fed one closed bar at a    |
//| time. Twin of python/gold_scalper/features/indicators.py; the     |
//| parity test checks both give the same numbers.                    |
//| Value() is EMPTY_VALUE until the indicator is ready.             |
//+------------------------------------------------------------------+
#ifndef GS_INDICATORS_MQH
#define GS_INDICATORS_MQH

bool GsReady(const double v) { return v != EMPTY_VALUE; }

// EMA seeded with the simple average of the first n inputs; alpha = 2/(n+1).
class CEma
  {
private:
   int               m_n, m_count;
   double            m_alpha, m_sum, m_value;
public:
                     CEma(void) { Init(20); }
   void              Init(const int n) { m_n = n; m_alpha = 2.0 / (n + 1); m_count = 0; m_sum = 0; m_value = EMPTY_VALUE; }
   double            Update(const double x)
     {
      m_count++;
      if(m_value == EMPTY_VALUE)
        {
         m_sum += x;
         if(m_count == m_n) m_value = m_sum / m_n;
        }
      else
         m_value = m_value + m_alpha * (x - m_value);
      return m_value;
     }
   double            Value(void) const { return m_value; }
  };

// Average true range, Wilder smoothing, seeded with the mean of the first n true ranges.
class CWilderAtr
  {
private:
   int               m_n, m_count;
   double            m_prevClose, m_sum, m_value;
   bool              m_hasPrev;
public:
                     CWilderAtr(void) { Init(14); }
   void              Init(const int n) { m_n = n; m_count = 0; m_sum = 0; m_value = EMPTY_VALUE; m_hasPrev = false; m_prevClose = 0; }
   double            Update(const double h, const double l, const double c)
     {
      double tr = m_hasPrev ? MathMax(h, m_prevClose) - MathMin(l, m_prevClose) : h - l;
      m_prevClose = c;
      m_hasPrev = true;
      m_count++;
      if(m_value == EMPTY_VALUE)
        {
         m_sum += tr;
         if(m_count == m_n) m_value = m_sum / m_n;
        }
      else
         m_value = (m_value * (m_n - 1) + tr) / m_n;
      return m_value;
     }
   double            Value(void) const { return m_value; }
  };

// Wilder RSI. Seed: mean gain and loss of the first n changes.
class CRsi
  {
private:
   int               m_n, m_count;
   double            m_prev, m_g, m_l, m_value;
   bool              m_hasPrev;
public:
                     CRsi(void) { Init(14); }
   void              Init(const int n) { m_n = n; m_count = 0; m_g = 0; m_l = 0; m_value = EMPTY_VALUE; m_hasPrev = false; m_prev = 0; }
   double            Update(const double c)
     {
      if(!m_hasPrev) { m_prev = c; m_hasPrev = true; return EMPTY_VALUE; }
      double ch = c - m_prev;
      m_prev = c;
      double gain = MathMax(ch, 0.0), loss = MathMax(-ch, 0.0);
      m_count++;
      if(m_count <= m_n)
        {
         m_g += gain;
         m_l += loss;
         if(m_count < m_n) return EMPTY_VALUE;
         m_g /= m_n;
         m_l /= m_n;
        }
      else
        {
         m_g = (m_g * (m_n - 1) + gain) / m_n;
         m_l = (m_l * (m_n - 1) + loss) / m_n;
        }
      m_value = (m_l == 0) ? 100.0 : 100.0 - 100.0 / (1.0 + m_g / m_l);
      return m_value;
     }
   double            Value(void) const { return m_value; }
  };

// Wilder ADX. Ready after 2n bars.
class CAdx
  {
private:
   int               m_n, m_count, m_dxCount;
   double            m_ph, m_pl, m_pc, m_tr, m_pdm, m_mdm, m_dxSum, m_value;
   bool              m_hasPrev;
public:
                     CAdx(void) { Init(14); }
   void              Init(const int n)
     {
      m_n = n; m_count = 0; m_dxCount = 0; m_hasPrev = false;
      m_ph = m_pl = m_pc = m_tr = m_pdm = m_mdm = m_dxSum = 0; m_value = EMPTY_VALUE;
     }
   double            Update(const double h, const double l, const double c)
     {
      if(!m_hasPrev) { m_ph = h; m_pl = l; m_pc = c; m_hasPrev = true; return EMPTY_VALUE; }
      double up = h - m_ph, dn = m_pl - l;
      double pdm = (up > dn && up > 0) ? up : 0.0;
      double mdm = (dn > up && dn > 0) ? dn : 0.0;
      double tr = MathMax(h, m_pc) - MathMin(l, m_pc);
      m_ph = h; m_pl = l; m_pc = c;
      m_count++;
      if(m_count <= m_n)
        {
         m_tr += tr; m_pdm += pdm; m_mdm += mdm;
         if(m_count < m_n) return EMPTY_VALUE;
        }
      else
        {
         m_tr = m_tr - m_tr / m_n + tr;
         m_pdm = m_pdm - m_pdm / m_n + pdm;
         m_mdm = m_mdm - m_mdm / m_n + mdm;
        }
      if(m_tr <= 0) return m_value;
      double pdi = 100.0 * m_pdm / m_tr, mdi = 100.0 * m_mdm / m_tr;
      double s = pdi + mdi;
      double dx = (s == 0) ? 0.0 : 100.0 * MathAbs(pdi - mdi) / s;
      if(m_value == EMPTY_VALUE)
        {
         m_dxCount++;
         m_dxSum += dx;
         if(m_dxCount == m_n) m_value = m_dxSum / m_n;
        }
      else
         m_value = (m_value * (m_n - 1) + dx) / m_n;
      return m_value;
     }
   double            Value(void) const { return m_value; }
  };

// Median of the last n values (mean of the two middle values for even n).
class CRollingMedian
  {
private:
   int               m_n, m_count, m_pos;
   double            m_buf[];
   double            m_value;
public:
                     CRollingMedian(void) { Init(96); }
   void              Init(const int n) { m_n = n; m_count = 0; m_pos = 0; ArrayResize(m_buf, n); m_value = EMPTY_VALUE; }
   double            Update(const double x)
     {
      m_buf[m_pos] = x;
      m_pos = (m_pos + 1) % m_n;
      if(m_count < m_n) m_count++;
      if(m_count == m_n)
        {
         double s[];
         ArrayCopy(s, m_buf);
         ArraySort(s);
         int m = m_n / 2;
         m_value = (m_n % 2 == 1) ? s[m] : (s[m - 1] + s[m]) / 2.0;
        }
      return m_value;
     }
   double            Value(void) const { return m_value; }
  };

// Fractal swings: the middle of 2k+1 bars is a swing high if its high is strictly above all others.
// Confirmed k bars late, so no look-ahead at decision time.
class CSwings
  {
private:
   int               m_k, m_count;
   double            m_h[], m_l[];   // oldest first
public:
   double            lastHigh, lastLow;
   bool              newHigh, newLow;
                     CSwings(void) { Init(2); }
   void              Init(const int k)
     {
      m_k = k; m_count = 0;
      ArrayResize(m_h, 2 * k + 1); ArrayResize(m_l, 2 * k + 1);
      lastHigh = EMPTY_VALUE; lastLow = EMPTY_VALUE; newHigh = false; newLow = false;
     }
   void              Update(const double h, const double l)
     {
      int w = 2 * m_k + 1;
      for(int i = 0; i < w - 1; i++) { m_h[i] = m_h[i + 1]; m_l[i] = m_l[i + 1]; }
      m_h[w - 1] = h; m_l[w - 1] = l;
      newHigh = false; newLow = false;
      if(m_count < w) m_count++;
      if(m_count < w) return;
      bool isH = true, isL = true;
      for(int i = 0; i < w; i++)
        {
         if(i == m_k) continue;
         if(!(m_h[m_k] > m_h[i])) isH = false;
         if(!(m_l[m_k] < m_l[i])) isL = false;
        }
      if(isH) { lastHigh = m_h[m_k]; newHigh = true; }
      if(isL) { lastLow = m_l[m_k]; newLow = true; }
     }
  };

#endif
