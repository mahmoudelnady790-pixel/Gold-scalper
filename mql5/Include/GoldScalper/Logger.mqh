//+------------------------------------------------------------------+
//| Logger.mqh - daily rotating text log in MQL5/Files/GoldScalper/   |
//+------------------------------------------------------------------+
#ifndef GS_LOGGER_MQH
#define GS_LOGGER_MQH

enum ENUM_GS_LOG_LEVEL { GS_LOG_DEBUG = 0, GS_LOG_INFO = 1, GS_LOG_WARN = 2, GS_LOG_ERROR = 3 };

class CLogger
  {
private:
   string            m_dir;
   ENUM_GS_LOG_LEVEL m_min;
   bool              m_echo;

   string            LevelName(const ENUM_GS_LOG_LEVEL lvl)
     {
      switch(lvl)
        {
         case GS_LOG_DEBUG: return "DEBUG";
         case GS_LOG_INFO:  return "INFO";
         case GS_LOG_WARN:  return "WARN";
         default:           return "ERROR";
        }
     }

public:
                     CLogger(void) : m_dir("GoldScalper\\logs"), m_min(GS_LOG_INFO), m_echo(true) {}

   void              SetLevel(const ENUM_GS_LOG_LEVEL lvl) { m_min = lvl; }
   void              SetEcho(const bool echo) { m_echo = echo; }

   void              Write(const ENUM_GS_LOG_LEVEL lvl, const string module, const string msg)
     {
      if(lvl < m_min)
         return;
      datetime srv = TimeTradeServer();
      string line = TimeToString(srv, TIME_DATE | TIME_SECONDS) + " [" + LevelName(lvl) + "] " + module + ": " + msg;
      if(m_echo)
         Print(line);
      MqlDateTime t;
      TimeToStruct(srv, t);
      string file = StringFormat("%s\\%04d%02d%02d.log", m_dir, t.year, t.mon, t.day);
      int h = FileOpen(file, FILE_READ | FILE_WRITE | FILE_TXT | FILE_SHARE_READ, 0, CP_UTF8);
      if(h == INVALID_HANDLE)
         return;
      FileSeek(h, 0, SEEK_END);
      FileWriteString(h, line + "\r\n");
      FileClose(h);
     }

   void              Info(const string module, const string msg)  { Write(GS_LOG_INFO, module, msg); }
   void              Warn(const string module, const string msg)  { Write(GS_LOG_WARN, module, msg); }
   void              Error(const string module, const string msg) { Write(GS_LOG_ERROR, module, msg); }
   void              Debug(const string module, const string msg) { Write(GS_LOG_DEBUG, module, msg); }
  };

#endif
