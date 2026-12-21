# Build the PRO-10 CUPS filters. install.sh runs this; `make` alone builds in place.
CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra
# -ffp-contract=off: no fused multiply-add, so the colour maths matches the
# float32 reference (tools/pro10re) bit for bit.
CFLAGS += -std=gnu99 -ffp-contract=off $(shell cups-config --cflags 2>/dev/null)
LDLIBS += $(shell cups-config --libs 2>/dev/null || echo -lcups)

all: rastertopro10 commandtopro10

rastertopro10: src/rastertopro10.c src/pro10-tables.h src/pro10-sizes.h
	$(CC) $(CFLAGS) -o $@ src/rastertopro10.c $(LDFLAGS) $(LDLIBS)

commandtopro10: src/commandtopro10.c
	$(CC) $(CFLAGS) -o $@ src/commandtopro10.c

clean:
	rm -f rastertopro10 commandtopro10

.PHONY: all clean
