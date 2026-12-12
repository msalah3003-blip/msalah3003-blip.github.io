#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fixtures for the schedule read-out.

The point is not that the scan runs. It is that a stalled scan is visible to a
reader who arrives later, when nothing has been written since.

Run: python3 -m unittest test_schedule -v   (from empire-app/gapengine)
"""

import unittest
from datetime import datetime, timezone

from schedule_state import evaluate, next_slot, schedule_state, GRACE_MINUTES


def utc(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc)


class NextSlot(unittest.TestCase):
    def test_after_midnight_goes_to_seven_past_three(self):
        self.assertEqual(next_slot(utc(2026, 12, 12, 0, 30)), utc(2026, 12, 12, 3, 7))

    def test_exactly_on_a_slot_moves_to_the_following_one(self):
        self.assertEqual(next_slot(utc(2026, 12, 12, 3, 7)), utc(2026, 12, 12, 6, 7))

    def test_last_slot_of_the_day_rolls_over(self):
        self.assertEqual(next_slot(utc(2026, 12, 12, 21, 30)), utc(2026, 12, 13, 0, 7))


class AtWriteTime(unittest.TestCase):
    def test_no_history_is_unknown_not_ok(self):
        state = schedule_state([], now=utc(2026, 12, 12, 22, 0))
        self.assertEqual(state["status_at_write"], "unknown")
        self.assertIsNone(state["last_success_at"])

    def test_run_inside_its_window_is_ok(self):
        state = schedule_state([utc(2026, 12, 12, 18, 5)], now=utc(2026, 12, 12, 18, 40))
        self.assertEqual(state["expected_next_at"], "2026-12-12T21:07:00Z")
        self.assertEqual(state["status_at_write"], "ok")
        self.assertEqual(state["missed_slots_at_write"], 0)

    def test_late_but_inside_the_grace_is_still_ok(self):
        from datetime import timedelta
        now = utc(2026, 12, 12, 21, 7) + timedelta(minutes=GRACE_MINUTES - 1)
        state = schedule_state([utc(2026, 12, 12, 18, 5)], now=now)
        self.assertEqual(state["status_at_write"], "ok")
        self.assertEqual(state["minutes_late_at_write"], GRACE_MINUTES - 1)

    def test_past_the_grace_is_late(self):
        state = schedule_state([utc(2026, 12, 12, 18, 5)], now=utc(2026, 12, 12, 22, 0))
        self.assertEqual(state["status_at_write"], "late")
        self.assertEqual(state["minutes_late_at_write"], 53)
        self.assertEqual(state["missed_slots_at_write"], 1)

    def test_two_missed_slots_are_counted(self):
        # last success 12:05 -> due 15:07; by 22:00 the 15:07, 18:07 and 21:07
        # slots are all past their grace.
        state = schedule_state([utc(2026, 12, 12, 12, 5)], now=utc(2026, 12, 12, 22, 0))
        self.assertEqual(state["status_at_write"], "late")
        self.assertEqual(state["expected_next_at"], "2026-12-12T15:07:00Z")
        self.assertEqual(state["missed_slots_at_write"], 3)

    def test_a_fresh_run_clears_the_stall(self):
        state = schedule_state(
            [utc(2026, 12, 12, 12, 5), utc(2026, 12, 12, 21, 50)],
            now=utc(2026, 12, 12, 21, 55))
        self.assertEqual(state["status_at_write"], "ok")
        self.assertEqual(state["last_success_at"], "2026-12-12T21:50:00Z")
        self.assertEqual(state["expected_next_at"], "2026-12-13T00:07:00Z")


class CoverageVersusCron(unittest.TestCase):
    def test_a_push_covers_the_next_slot_without_proving_the_cron(self):
        # 17:56 push, 11 minutes before the 18:07 slot: the work is covered, but
        # the schedule never fired and the payload must say so.
        state = schedule_state([utc(2026, 12, 12, 17, 56)], now=utc(2026, 12, 12, 18, 0),
                               cron_times=[])
        self.assertEqual(state["covered_through"], "2026-12-12T18:07:00Z")
        self.assertEqual(state["expected_next_at"], "2026-12-12T21:07:00Z")
        self.assertEqual(state["cron"]["runs_seen"], 0)
        self.assertFalse(state["cron"]["proven"])

    def test_a_cron_run_is_recorded_separately(self):
        state = schedule_state([utc(2026, 12, 12, 21, 9)], now=utc(2026, 12, 12, 21, 10),
                               cron_times=[utc(2026, 12, 12, 21, 9)])
        self.assertTrue(state["cron"]["proven"])
        self.assertEqual(state["cron"]["last_cron_run_at"], "2026-12-12T21:09:00Z")


class ReadLater(unittest.TestCase):
    """A stored payload read long after it was written, with no write in between."""

    def payload(self):
        return schedule_state([utc(2026, 12, 12, 18, 5)], now=utc(2026, 12, 12, 18, 10))

    def test_stored_ok_turns_late_for_a_later_reader(self):
        stored = self.payload()
        self.assertEqual(stored["status_at_write"], "ok")
        later = evaluate(stored, now=utc(2026, 12, 12, 22, 30))
        self.assertEqual(later["status"], "late")
        self.assertEqual(later["minutes_late"], 83)
        self.assertEqual(later["missed_slots"], 1)

    def test_the_same_payload_is_still_ok_inside_its_window(self):
        later = evaluate(self.payload(), now=utc(2026, 12, 12, 21, 30))
        self.assertEqual(later["status"], "ok")
        self.assertEqual(later["deadline"], "2026-12-12T21:52:00Z")

    def test_a_day_old_payload_reports_every_missed_slot(self):
        # due 21:07 on the 12th; by 03:00 on the 13th the 21:07 and 00:07 slots
        # are past their grace, and 03:07 is not yet.
        later = evaluate(self.payload(), now=utc(2026, 12, 13, 3, 0))
        self.assertEqual(later["status"], "late")
        self.assertEqual(later["missed_slots"], 2)

    def test_an_empty_payload_stays_unknown(self):
        self.assertEqual(evaluate({}, now=utc(2026, 12, 12, 22, 0))["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
