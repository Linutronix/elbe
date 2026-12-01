/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 * SPDX-FileCopyrightText: Linutronix GmbH
 */

#include <stdio.h>

#include <helloworld.h>

int main(void)
{
	puts(helloworld_message());
	return 0;
}
