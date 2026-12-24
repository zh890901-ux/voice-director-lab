from ndi import *
lib=c.CDLL('/Library/NDI SDK for Apple/lib/macOS/libndi.dylib')
lib.NDIlib_initialize()
lib.NDIlib_find_create_v2.restype=c.c_void_p
p=c.c_void_p(lib.NDIlib_find_create_v2(None))
class Source(c.Structure):
 _fields_=[('name',c.c_char_p),('url',c.c_char_p)]
lib.NDIlib_find_get_current_sources.restype=c.POINTER(Source)
n=c.c_uint32()
time.sleep(2)
s=lib.NDIlib_find_get_current_sources(p,c.byref(n))
print('NDI local discovery',sum(b'FS-LAB-' in s[i].name for i in range(n.value)))
lib.NDIlib_find_destroy(p)
lib.NDIlib_destroy()
