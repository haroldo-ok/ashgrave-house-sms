DEVKIT ?= $(HOME)/.devkitsms
PROG   := ashgrave
CC     := sdcc
include gen/banks.mk
BANKRELS := $(addprefix build/bank,$(addsuffix .rel,$(BANKS)))
CFLAGS := -mz80 -I$(DEVKIT)/include --peep-file $(DEVKIT)/include/peep-rules.txt -Isrc -Igen --opt-code-speed
LDFLAGS := -mz80 --no-std-crt0 --data-loc 0xC000 $(BANKFLAGS)
OBJS := build/main.rel build/sound.rel build/fixed.rel

all: $(PROG).sms

build/%.rel: src/%.c src/*.h gen/assets.h
	$(CC) $(CFLAGS) -c $< -o $@
build/fixed.rel: gen/fixed.c gen/assets.h
	$(CC) $(CFLAGS) -c $< -o $@
build/bank%.rel: gen/bank%.c
	$(CC) -mz80 --constseg BANK$* -c $< -o $@

$(PROG).ihx: $(OBJS) $(BANKRELS)
	$(CC) -o $@ $(LDFLAGS) $(DEVKIT)/lib/crt0_sms.rel $(OBJS) $(DEVKIT)/lib/SMSlib.lib $(BANKRELS)
$(PROG).sms: $(PROG).ihx
	ihx2sms $< $@

playtest: $(PROG).sms
	smstest $(PROG).sms tests/playtest.txt
clean:
	rm -f build/*.rel build/*.asm build/*.lst build/*.sym *.ihx *.sms *.noi *.map *.lk
.PHONY: all clean playtest
