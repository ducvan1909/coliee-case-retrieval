"""Built-in process counters; missing platform support remains UNKNOWN (None)."""
import os

def memory_usage():
 if os.name!='nt':return dict(current_working_set_bytes=None,lifetime_peak_working_set_bytes=None,source='UNKNOWN_UNSUPPORTED_PLATFORM')
 try:
  import ctypes
  class Counters(ctypes.Structure):_fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]
  value=Counters();value.cb=ctypes.sizeof(value);ctypes.windll.kernel32.GetCurrentProcess.restype=ctypes.c_void_p;fn=ctypes.windll.psapi.GetProcessMemoryInfo;fn.argtypes=[ctypes.c_void_p,ctypes.POINTER(Counters),ctypes.c_ulong]
  if not fn(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(value),value.cb):raise OSError('Process counter unavailable')
  return dict(current_working_set_bytes=value.WorkingSetSize,lifetime_peak_working_set_bytes=value.PeakWorkingSetSize,source='WINDOWS_PROCESS_MEMORY_COUNTERS')
 except Exception:return dict(current_working_set_bytes=None,lifetime_peak_working_set_bytes=None,source='UNKNOWN_COUNTER_FAILED')
