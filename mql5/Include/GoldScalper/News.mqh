//+------------------------------------------------------------------+
//| News.mqh - high-impact news blackout (D9), Phase 3.               |
//| Live: MT5 economic calendar (times are trade-server time).        |
//| Strategy tester: the calendar is not available, so events are read|
//| from Files/GoldScalper/news_events.csv written by the script      |
//| ExportNewsCalendar.mq5 (time_server;currency;importance;name).    |
//+------------------------------------------------------------------+
#ifndef GS_NEWS_MQH
#define GS_NEWS_MQH

#define GS_NEWS_FILE "GoldScalper\\news_events.csv"

class CNewsFilter
  {
private:
   datetime          m_events[];     // sorted, server time
   string            m_currency;
   int               m_minImportance;
   datetime          m_loadedUntil;
   bool              m_fromFile;
   bool              m_ok;

   bool              LoadCalendar(const datetime from, const datetime to)
     {
      MqlCalendarValue vals[];
      ResetLastError();
      int n = CalendarValueHistory(vals, from, to, NULL, m_currency);
      if(n < 0) return false;
      ArrayResize(m_events, 0);
      for(int i = 0; i < n; i++)
        {
         MqlCalendarEvent ev;
         if(!CalendarEventById(vals[i].event_id, ev)) continue;
         if((int)ev.importance < m_minImportance) continue;
         int k = ArraySize(m_events);
         ArrayResize(m_events, k + 1);
         m_events[k] = vals[i].time;
        }
      ArraySort(m_events);
      return true;
     }

   bool              LoadFile(void)
     {
      int h = FileOpen(GS_NEWS_FILE, FILE_READ | FILE_TXT | FILE_ANSI);
      if(h == INVALID_HANDLE) return false;
      ArrayResize(m_events, 0);
      bool header = true;
      while(!FileIsEnding(h))
        {
         string line = FileReadString(h);
         if(header) { header = false; continue; }
         string f[];
         if(StringSplit(line, ';', f) < 3) continue;
         if(f[1] != m_currency || (int)StringToInteger(f[2]) < m_minImportance) continue;
         int k = ArraySize(m_events);
         ArrayResize(m_events, k + 1);
         m_events[k] = StringToTime(f[0]);
        }
      FileClose(h);
      ArraySort(m_events);
      return true;
     }

public:
                     CNewsFilter(void) : m_currency("USD"), m_minImportance(CALENDAR_IMPORTANCE_HIGH),
                                         m_loadedUntil(0), m_fromFile(false), m_ok(false) { }

   // Call on init and from OnTimer. Live: reloads every hour for the next 2 days.
   void              Refresh(const datetime now)
     {
      if(MQLInfoInteger(MQL_TESTER))
        {
         if(!m_fromFile) { m_ok = LoadFile(); m_fromFile = true; }
         return;
        }
      if(now < m_loadedUntil - 47 * 3600) return;
      m_ok = LoadCalendar(now - 6 * 3600, now + 48 * 3600);
      if(m_ok) m_loadedUntil = now + 48 * 3600;
     }

   // Unknown news state counts as a blackout (safe default), unless both windows are 0.
   bool              InBlackout(const datetime now, const int beforeMin, const int afterMin) const
     {
      if(beforeMin <= 0 && afterMin <= 0) return false;
      if(!m_ok) return true;
      for(int i = 0; i < ArraySize(m_events); i++)
        {
         datetime e = m_events[i];
         if(e >= now - afterMin * 60 && e <= now + beforeMin * 60) return true;
         if(e > now + beforeMin * 60) break;
        }
      return false;
     }

   bool              Available(void) const { return m_ok; }
   int               Count(void) const { return ArraySize(m_events); }
  };

#endif
