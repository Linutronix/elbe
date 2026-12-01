# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: Linutronix GmbH

libdir = $(DESTDIR)/usr/lib/$(DEB_HOST_MULTIARCH)

all: libhelloworld.so.1.0

libhelloworld.so.1.0: helloworld.c helloworld.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -fPIC -shared -Wl,-soname,libhelloworld.so.1 -o $@ $<

install: all
	install -D -m 644 libhelloworld.so.1.0 $(libdir)/libhelloworld.so.1.0
	ln -s libhelloworld.so.1.0 $(libdir)/libhelloworld.so.1
	ln -s libhelloworld.so.1 $(libdir)/libhelloworld.so
	install -D -m 644 helloworld.h $(DESTDIR)/usr/include/helloworld.h
