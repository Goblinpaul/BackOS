"""Windows.Graphics.Capture still frame of one window, by plain ctypes (no WinRT projection shipped).

SPEC-NATIVO "Miniaturas com conteudo real" (22/11 06:25): the PC still frame comes from WGC first,
PrintWindow(PW_RENDERFULLCONTENT) is the last resort (window_thumbs_win). Public, documented APIs only:
- D3D11CreateDevice (hardware, BGRA) -> CreateDirect3D11DeviceFromDXGIDevice (WinRT IDirect3DDevice);
- IGraphicsCaptureItemInterop::CreateForWindow(hwnd) -> GraphicsCaptureItem;
- Direct3D11CaptureFramePool.CreateFreeThreaded (B8G8R8A8, 1 buffer, item size) + CaptureSession;
- the first frame is copied to a CPU staging texture and read once; everything is then closed.

What Windows decides stays Windows' decision: a window with a display affinity comes back black (we
never even ask: window_thumbs_win checks the affinity first); the yellow capture border is the
system's indicator, we only *ask* to drop it through the public IsBorderRequired property, and
when Windows says no the border shows. The cursor is left out (IsCursorCaptureEnabled = false).
Nothing here elevates, sends input or keeps a frame: one picture in memory, returned as a QImage.

`capture(hwnd)` -> (QImage of the window's visible frame, (left, top, right, bottom) of that frame
in screen pixels) or None when WGC is missing, refuses or times out; the caller falls back.
"""

import ctypes
import os
import time
from ctypes import wintypes

from PySide6.QtGui import QImage

TIMEOUT_S = 1.0          # first frame normally arrives in one or two compositor ticks
B8G8R8A8 = 87            # DirectXPixelFormat.B8G8R8A8UIntNormalized == DXGI_FORMAT_B8G8R8A8_UNORM
MAX_PIXELS = 64_000_000


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        h = text.replace("-", "")
        self.Data1, self.Data2, self.Data3 = int(h[0:8], 16), int(h[8:12], 16), int(h[12:16], 16)
        for i in range(8):
            self.Data4[i] = int(h[16 + 2 * i:18 + 2 * i], 16)


class _SizeInt32(ctypes.Structure):
    _fields_ = [("Width", ctypes.c_int32), ("Height", ctypes.c_int32)]


class _TEXTURE2D_DESC(ctypes.Structure):
    _fields_ = [("Width", wintypes.UINT), ("Height", wintypes.UINT), ("MipLevels", wintypes.UINT),
                ("ArraySize", wintypes.UINT), ("Format", wintypes.UINT),
                ("SampleCount", wintypes.UINT), ("SampleQuality", wintypes.UINT),
                ("Usage", wintypes.UINT), ("BindFlags", wintypes.UINT),
                ("CPUAccessFlags", wintypes.UINT), ("MiscFlags", wintypes.UINT)]


class _MAPPED(ctypes.Structure):
    _fields_ = [("pData", ctypes.c_void_p), ("RowPitch", wintypes.UINT), ("DepthPitch", wintypes.UINT)]


IID_ITEM_INTEROP = _GUID("3628E81B-3CAC-4C60-B7F4-23CE0E0C3356")
IID_ITEM = _GUID("79C3F95B-31F7-4EC2-A464-632EF5D30760")
IID_POOL_STATICS2 = _GUID("589B103F-6BBC-5DF5-A991-02E28B3B66D5")
IID_SESSION2 = _GUID("2C39AE40-7D2E-5044-804E-8B6799D4CF9E")
IID_SESSION3 = _GUID("F2CDD966-22AE-5EA1-9596-3A289344C3BE")
IID_CLOSABLE = _GUID("30D5A829-7FA4-4026-83BB-D75BAE4EA99E")
IID_DXGI_ACCESS = _GUID("A9B3D012-3DF2-4EE3-B8D1-8695F457D3C1")
IID_DXGI_DEVICE = _GUID("54EC77FA-1377-44E6-8C32-88FD5F44C84C")
IID_TEXTURE2D = _GUID("6F15AAF2-D208-4E89-9AB4-489535D34F9C")

# vtable slots (IUnknown 0-2, IInspectable 3-5, then the interface's own methods in IDL order)
_QI, _RELEASE = 0, 2
_INTEROP_CREATE_FOR_WINDOW = 3
_ITEM_GET_SIZE = 7
_POOL_STATICS2_CREATE_FREE_THREADED = 6
_POOL_TRY_GET_NEXT_FRAME, _POOL_CREATE_SESSION = 7, 10
_SESSION_START = 6
_SESSION2_PUT_CURSOR = 7
_SESSION3_PUT_BORDER = 7
_CLOSABLE_CLOSE = 6
_FRAME_GET_SURFACE, _FRAME_GET_CONTENT_SIZE = 6, 8
_DXGI_ACCESS_GET_INTERFACE = 3
_TEXTURE_GET_DESC = 10
_DEVICE_CREATE_TEXTURE2D, _DEVICE_GET_CONTEXT = 5, 40
_CONTEXT_MAP, _CONTEXT_UNMAP, _CONTEXT_COPY_RESOURCE = 14, 15, 47

_RPC_E_CHANGED_MODE = -2147417850  # 0x80010106: the Qt thread is already STA, WinRT works there too


def _method(ptr, index, *argtypes, restype=ctypes.c_long):
    vtable = ctypes.cast(ctypes.c_void_p(ptr), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtable[index])


def _call(ptr, index, argtypes, *args, restype=ctypes.c_long):
    return _method(ptr, index, *argtypes, restype=restype)(ptr, *args)


def _release(ptr):
    if ptr:
        _call(ptr, _RELEASE, (), restype=wintypes.ULONG)


def _query(ptr, iid):
    out = ctypes.c_void_p()
    hr = _call(ptr, _QI, (ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)),
               ctypes.byref(iid), ctypes.byref(out))
    return out.value if hr == 0 else None


def _close(ptr):
    closable = _query(ptr, IID_CLOSABLE) if ptr else None
    if closable:
        _call(closable, _CLOSABLE_CLOSE, ())
        _release(closable)


AVAILABLE = False
if os.name == "nt":
    try:
        _combase = ctypes.WinDLL("combase")
        _d3d11 = ctypes.WinDLL("d3d11")
        _dwmapi_wgc = ctypes.WinDLL("dwmapi")
        _combase.RoInitialize.argtypes = (ctypes.c_int,)
        _combase.RoInitialize.restype = ctypes.c_long
        _combase.WindowsCreateString.argtypes = (wintypes.LPCWSTR, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p))
        _combase.WindowsCreateString.restype = ctypes.c_long
        _combase.WindowsDeleteString.argtypes = (ctypes.c_void_p,)
        _combase.RoGetActivationFactory.argtypes = (ctypes.c_void_p, ctypes.POINTER(_GUID),
                                                    ctypes.POINTER(ctypes.c_void_p))
        _combase.RoGetActivationFactory.restype = ctypes.c_long
        _d3d11.D3D11CreateDevice.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, wintypes.UINT,
                                             ctypes.c_void_p, wintypes.UINT, wintypes.UINT,
                                             ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_int),
                                             ctypes.POINTER(ctypes.c_void_p))
        _d3d11.D3D11CreateDevice.restype = ctypes.c_long
        _d3d11.CreateDirect3D11DeviceFromDXGIDevice.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        _d3d11.CreateDirect3D11DeviceFromDXGIDevice.restype = ctypes.c_long
        _dwmapi_wgc.DwmGetWindowAttribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
        _dwmapi_wgc.DwmGetWindowAttribute.restype = ctypes.c_long
        AVAILABLE = True
    except (OSError, AttributeError):   # Windows < 10 1803, or a stripped system: PrintWindow only
        AVAILABLE = False


def _factory(class_name, iid):
    hstring = ctypes.c_void_p()
    if _combase.WindowsCreateString(class_name, len(class_name), ctypes.byref(hstring)) != 0:
        return None
    try:
        out = ctypes.c_void_p()
        hr = _combase.RoGetActivationFactory(hstring, ctypes.byref(iid), ctypes.byref(out))
        return out.value if hr == 0 else None
    finally:
        _combase.WindowsDeleteString(hstring)


def frame_bounds(hwnd):
    """The window's visible frame (DWMWA_EXTENDED_FRAME_BOUNDS, no invisible resize borders): what
    a WGC frame covers. Screen pixels (the app is per-monitor DPI aware). None if DWM says no."""
    rect = wintypes.RECT()
    if _dwmapi_wgc.DwmGetWindowAttribute(int(hwnd), 9, ctypes.byref(rect), ctypes.sizeof(rect)) != 0:
        return None
    return rect.left, rect.top, rect.right, rect.bottom


def _device():
    """(d3d device, immediate context, WinRT IDirect3DDevice) or None."""
    device, context, level = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_int()
    hr = _d3d11.D3D11CreateDevice(None, 1, None, 0x20, None, 0, 7,   # HARDWARE, BGRA_SUPPORT, SDK 7
                                  ctypes.byref(device), ctypes.byref(level), ctypes.byref(context))
    if hr != 0:
        return None
    dxgi = _query(device.value, IID_DXGI_DEVICE)
    winrt = ctypes.c_void_p()
    hr = _d3d11.CreateDirect3D11DeviceFromDXGIDevice(dxgi, ctypes.byref(winrt)) if dxgi else -1
    _release(dxgi)
    if hr != 0:
        _release(context.value)
        _release(device.value)
        return None
    return device.value, context.value, winrt.value


def _read_frame(device, context, frame):
    """The frame's surface copied to a CPU staging texture: a QImage (content size) or None."""
    surface, access, texture, staging = ctypes.c_void_p(), None, ctypes.c_void_p(), ctypes.c_void_p()
    try:
        content = _SizeInt32()
        if _call(frame, _FRAME_GET_CONTENT_SIZE, (ctypes.POINTER(_SizeInt32),), ctypes.byref(content)) != 0:
            return None
        if _call(frame, _FRAME_GET_SURFACE, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(surface)) != 0:
            return None
        access = _query(surface.value, IID_DXGI_ACCESS)
        if not access or _call(access, _DXGI_ACCESS_GET_INTERFACE,
                               (ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)),
                               ctypes.byref(IID_TEXTURE2D), ctypes.byref(texture)) != 0:
            return None
        desc = _TEXTURE2D_DESC()
        _call(texture.value, _TEXTURE_GET_DESC, (ctypes.POINTER(_TEXTURE2D_DESC),), ctypes.byref(desc),
              restype=None)
        desc.MipLevels, desc.ArraySize, desc.SampleCount, desc.SampleQuality = 1, 1, 1, 0
        desc.Usage, desc.BindFlags, desc.CPUAccessFlags, desc.MiscFlags = 3, 0, 0x20000, 0  # STAGING, CPU READ
        if _call(device, _DEVICE_CREATE_TEXTURE2D,
                 (ctypes.POINTER(_TEXTURE2D_DESC), ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)),
                 ctypes.byref(desc), None, ctypes.byref(staging)) != 0:
            return None
        _call(context, _CONTEXT_COPY_RESOURCE, (ctypes.c_void_p, ctypes.c_void_p),
              staging.value, texture.value, restype=None)
        mapped = _MAPPED()
        if _call(context, _CONTEXT_MAP, (ctypes.c_void_p, wintypes.UINT, ctypes.c_int, wintypes.UINT,
                                         ctypes.POINTER(_MAPPED)),
                 staging.value, 0, 1, 0, ctypes.byref(mapped)) != 0:   # D3D11_MAP_READ
            return None
        try:
            width = min(int(content.Width), int(desc.Width))
            height = min(int(content.Height), int(desc.Height))
            if width <= 0 or height <= 0:
                return None
            data = ctypes.string_at(mapped.pData, mapped.RowPitch * height)
            return QImage(data, width, height, mapped.RowPitch, QImage.Format.Format_ARGB32).convertToFormat(
                QImage.Format.Format_RGB32)
        finally:
            _call(context, _CONTEXT_UNMAP, (ctypes.c_void_p, wintypes.UINT), staging.value, 0, restype=None)
    finally:
        _release(staging.value)
        _release(texture.value)
        _release(access)
        _release(surface.value)


def capture(hwnd, timeout=TIMEOUT_S):
    """One WGC still of `hwnd`: (QImage, frame_bounds) or None (caller falls back to PrintWindow).
    The caller has already refused windows with a display affinity."""
    if not AVAILABLE or not hwnd:
        return None
    hr = _combase.RoInitialize(1)   # RO_INIT_MULTITHREADED; S_FALSE / changed mode are fine
    if hr not in (0, 1, _RPC_E_CHANGED_MODE):
        return None
    bounds = frame_bounds(hwnd)
    if bounds is None:
        return None
    interop = item = statics = pool = session = frame = None
    devices = None
    try:
        interop = _factory("Windows.Graphics.Capture.GraphicsCaptureItem", IID_ITEM_INTEROP)
        statics = _factory("Windows.Graphics.Capture.Direct3D11CaptureFramePool", IID_POOL_STATICS2)
        if not interop or not statics:
            return None
        out = ctypes.c_void_p()
        if _call(interop, _INTEROP_CREATE_FOR_WINDOW,
                 (wintypes.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)),
                 int(hwnd), ctypes.byref(IID_ITEM), ctypes.byref(out)) != 0 or not out.value:
            return None
        item = out.value
        size = _SizeInt32()
        if _call(item, _ITEM_GET_SIZE, (ctypes.POINTER(_SizeInt32),), ctypes.byref(size)) != 0 or \
                size.Width <= 0 or size.Height <= 0 or size.Width * size.Height > MAX_PIXELS:
            return None
        devices = _device()
        if devices is None:
            return None
        device, context, winrt_device = devices
        out = ctypes.c_void_p()
        if _call(statics, _POOL_STATICS2_CREATE_FREE_THREADED,
                 (ctypes.c_void_p, ctypes.c_int, ctypes.c_int32, _SizeInt32, ctypes.POINTER(ctypes.c_void_p)),
                 winrt_device, B8G8R8A8, 1, size, ctypes.byref(out)) != 0 or not out.value:
            return None
        pool = out.value
        out = ctypes.c_void_p()
        if _call(pool, _POOL_CREATE_SESSION, (ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)),
                 item, ctypes.byref(out)) != 0 or not out.value:
            return None
        session = out.value
        for iid, slot in ((IID_SESSION2, _SESSION2_PUT_CURSOR), (IID_SESSION3, _SESSION3_PUT_BORDER)):
            extra = _query(session, iid)   # older Windows: the property is missing, nothing to do
            if extra:
                _call(extra, slot, (ctypes.c_bool,), False)   # Windows may refuse: then it stays
                _release(extra)
        if _call(session, _SESSION_START, ()) != 0:
            return None
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            out = ctypes.c_void_p()
            if _call(pool, _POOL_TRY_GET_NEXT_FRAME, (ctypes.POINTER(ctypes.c_void_p),), ctypes.byref(out)) != 0:
                return None
            if out.value:
                frame = out.value
                break
            time.sleep(0.01)
        if not frame:
            return None
        image = _read_frame(device, context, frame)
        return (image, bounds) if image is not None and not image.isNull() else None
    except OSError:
        return None
    finally:
        for closable in (frame, session, pool):
            if closable:
                _close(closable)
                _release(closable)
        if devices is not None:
            for ptr in reversed(devices):
                _release(ptr)
        for ptr in (item, statics, interop):
            _release(ptr)
