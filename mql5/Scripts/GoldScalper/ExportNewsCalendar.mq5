//+------------------------------------------------------------------+
//| ExportNewsCalendar.mq5 - read-only. Writes USD/EUR calendar       |
//| events (server time) to Files/GoldScalper/news_events.csv so the  |
//| tester and the Python research can apply the same news blackout.  |
//+------------------------------------------------------------------+
#property copyright "Gold Scalper project"
#property version   "1.00"
#property script_show_inputs

input datetime InpFrom = D'2024.01.01';
input int      InpDaysAhead = 30;

void OnStart()
  {
   datetime to = TimeTradeServer() + InpDaysAhead * 86400;
   string currencies[] = {"USD", "EUR"};
   int h = FileOpen("GoldScalper\\news_events.csv", FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) { Print("cannot open output file, error ", GetLastError()); return; }
   FileWriteString(h, "time_server;currency;importance;name\r\n");
   int total = 0;
   for(int c = 0; c < ArraySize(currencies); c++)
     {
      MqlCalendarValue vals[];
      int n = CalendarValueHistory(vals, InpFrom, to, NULL, currencies[c]);
      if(n < 0) { Print("calendar not available for ", currencies[c], ", error ", GetLastError()); continue; }
      for(int i = 0; i < n; i++)
        {
         MqlCalendarEvent ev;
         if(!CalendarEventById(vals[i].event_id, ev)) continue;
         if(ev.importance < CALENDAR_IMPORTANCE_MODERATE) continue;
         string name = ev.name;
         StringReplace(name, ";", ",");
         FileWriteString(h, TimeToString(vals[i].time, TIME_DATE | TIME_MINUTES) + ";" + currencies[c] + ";" +
                         IntegerToString((int)ev.importance) + ";" + name + "\r\n");
         total++;
        }
     }
   FileClose(h);
   Print("ExportNewsCalendar: ", total, " events written to MQL5/Files/GoldScalper/news_events.csv");
  }
