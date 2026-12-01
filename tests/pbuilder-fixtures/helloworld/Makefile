# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: Linutronix GmbH

all: helloworld

helloworld: main.c
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o $@ $< -lhelloworld

install: all
	install -D -m 755 helloworld $(DESTDIR)/usr/bin/helloworld
