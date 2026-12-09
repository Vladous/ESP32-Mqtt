#include "../DbSyncGate.h"

#include <cassert>
#include <cstdint>
#include <stdio.h>

int main() {
  DbSyncGate zeroStart;
  assert(zeroStart.shouldRequest(0));
  assert(!zeroStart.shouldRequest(100));
  assert(zeroStart.shouldRequest(5000));
  assert(!zeroStart.timedOut(29999));
  assert(zeroStart.timedOut(30000));

  // Default 20 s reporting interval: the 30 s timeout is only checked on
  // report cycles, so the third cycle releases the gate at about 40 s.
  DbSyncGate defaultBoot;
  assert(defaultBoot.shouldRequest(1000));
  assert(!defaultBoot.shouldRequest(2000));
  assert(!defaultBoot.timedOut(2000));
  assert(defaultBoot.shouldRequest(21000));
  assert(!defaultBoot.timedOut(21000));
  assert(defaultBoot.shouldRequest(41000));
  assert(defaultBoot.timedOut(41000));
  defaultBoot.finish();
  assert(!defaultBoot.awaiting());

  // A 1 s reporting interval still throttles requests to 5 s; six retries
  // exhaust before the 30 s timeout, matching the firmware's fallback branch.
  DbSyncGate shortCycleBoot;
  assert(shortCycleBoot.shouldRequest(1000));
  assert(!shortCycleBoot.shouldRequest(2000));
  assert(shortCycleBoot.shouldRequest(6000));
  assert(shortCycleBoot.shouldRequest(11000));
  assert(shortCycleBoot.shouldRequest(16000));
  assert(shortCycleBoot.shouldRequest(21000));
  assert(shortCycleBoot.shouldRequest(26000));
  assert(shortCycleBoot.retriesExhausted());
  assert(!shortCycleBoot.timedOut(26000));

  // A DB-sync response ends the wait, so later cycles do not retry.
  shortCycleBoot.finish();
  assert(!shortCycleBoot.shouldRequest(31000));
  assert(!shortCycleBoot.retriesExhausted());

  puts("PASS firmware DB-sync gate: default timeout, retry cap, completion");
}
