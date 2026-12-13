//+------------------------------------------------------------------+
//| DumpSymbolSpec.mq5 - read-only: writes gold specs to              |
//| MQL5/Files/GoldScalper/symbol_spec_<SYMBOL>.json and the log.     |
//| Sends no orders. Asks for no login data.                          |
//+------------------------------------------------------------------+
#property copyright "Gold Scalper project"
#property version   "0.10"
#property script_show_inputs

#include <GoldScalper/SymbolSpec.mqh>

input string InpSymbol = "";   // empty = chart symbol

void OnStart()
  {
   string sym = (InpSymbol != "" ? InpSymbol : _Symbol);
   SSymbolSpec s;
   string err;
   if(!CSymbolSpecReader::Read(sym, s, err))
     {
      Print("DumpSymbolSpec: ", err);
      return;
     }
   string json = CSymbolSpecReader::ToJson(s);
   Print(json);
   string path = "GoldScalper\\symbol_spec_" + sym + ".json";
   int h = FileOpen(path, FILE_WRITE | FILE_TXT, 0, CP_UTF8);
   if(h == INVALID_HANDLE)
     {
      Print("DumpSymbolSpec: cannot write ", path, " error ", GetLastError());
      return;
     }
   FileWriteString(h, json);
   FileClose(h);
   Print("DumpSymbolSpec: saved MQL5\\Files\\", path,
         ". Commission is not in symbol specs: read DEAL_COMMISSION from a demo trade or the broker's site.");
  }
