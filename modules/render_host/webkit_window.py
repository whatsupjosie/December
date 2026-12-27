"""Isolated GTK event loop for the optional Linux reconstruction renderer."""
import ctypes as C
import sys


def main():
    gtk = C.CDLL("libgtk-3.so.0")
    web = C.CDLL("libwebkit2gtk-4.1.so.0")
    ptr, integer = C.c_void_p, C.c_int

    def bind(lib, name, result, *args):
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = args, result
        return fn

    if not bind(gtk, "gtk_init_check", integer, ptr, ptr)(None, None):
        sys.exit("Cannot open GTK display")
    if len(sys.argv) == 1:
        return
    window = bind(gtk, "gtk_window_new", ptr, integer)(0)
    view = bind(web, "webkit_web_view_new", ptr)()
    settings = bind(web, "webkit_web_view_get_settings", ptr, ptr)(view)
    bind(web, "webkit_settings_set_enable_webgl", None, ptr, integer)(settings, 1)
    bind(gtk, "gtk_window_set_default_size", None, ptr, integer, integer)(window, 1280, 720)
    bind(gtk, "gtk_container_add", None, ptr, ptr)(window, view)
    bind(gtk, "gtk_widget_show_all", None, ptr)(window)
    bind(web, "webkit_web_view_load_uri", None, ptr, C.c_char_p)(view, sys.stdin.buffer.readline().strip())
    bind(gtk, "gtk_main", None)()


if __name__ == "__main__":
    main()
