//+------------------------------------------------------------------+
//| ServerTime.mqh - day and week keys from broker server time only   |
//+------------------------------------------------------------------+
#ifndef GS_SERVERTIME_MQH
#define GS_SERVERTIME_MQH

class CServerTime
  {
public:
   // "YYYY-MM-DD" of a server timestamp. Never uses the PC clock (TimeLocal).
   static string     DayKey(const datetime serverTime)
     {
      MqlDateTime t;
      TimeToStruct(serverTime, t);
      return StringFormat("%04d-%02d-%02d", t.year, t.mon, t.day);
     }

   // Week key = server date of the Monday of that week. Weekend maps to the previous Monday.
   static string     WeekKey(const datetime serverTime)
     {
      MqlDateTime t;
      TimeToStruct(serverTime, t);
      int dow = t.day_of_week;              // 0 = Sunday
      int back = (dow == 0 ? 6 : dow - 1);  // days since Monday
      datetime midnight = serverTime - (t.hour * 3600 + t.min * 60 + t.sec);
      return DayKey(midnight - back * 86400);
     }

   // Parse "HH:MM-HH:MM" and test if serverTime is inside (supports windows past midnight).
   static bool       InWindow(const datetime serverTime, const string window)
     {
      if(StringLen(window) != 11) return false;
      int s = (int)StringToInteger(StringSubstr(window, 0, 2)) * 60 + (int)StringToInteger(StringSubstr(window, 3, 2));
      int e = (int)StringToInteger(StringSubstr(window, 6, 2)) * 60 + (int)StringToInteger(StringSubstr(window, 9, 2));
      MqlDateTime t;
      TimeToStruct(serverTime, t);
      int m = t.hour * 60 + t.min;
      if(s <= e) return m >= s && m < e;
      return m >= s || m < e;
     }
  };

#endif
