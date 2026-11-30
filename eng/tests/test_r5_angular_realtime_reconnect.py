"""使用独立模拟回执回归 REALTIME-01 的现场判定器。"""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from r5_angular_realtime_reconnect import DATA, NOTIFIER, check_reconnect
from verify import VerificationError


class ReconnectEvidenceTests(unittest.TestCase):
    def setUp(self):
        target = {"tenantId": 12, "userId": 34}
        markers = ["REALTIME-01-test-1", "REALTIME-01-test-2"]
        old, new = [{"connection": connection, **target} for connection in ("original", "restored")]
        process = {"pid": 42, "manager": "OnlineClientManager"}
        original = {"sameDocument": True, "sameHub": True, "sameEntryPoints": True}
        payloads = [{"marker": marker, "notificationId": f"notice-{index}", "dataType": DATA, **target}
                    for index, marker in enumerate(markers, 1)]
        sends = [payload | {"started": at, "completed": at + 2,
                            "configuredNotifier": NOTIFIER, "resolvedNotifier": NOTIFIER}
                 for payload, at in zip(payloads, (100, 500), strict=True)]
        self.report = {
            "identity": target, "identityReads": [target.copy() for _ in range(4)],
            "markers": markers, "hostPid": 42, "initialSocket": 1, "reconnectedSocket": 2,
            "navigation": 0, "logins": 0, "pagesBeforeClose": 1, "pagesAfterClose": 0,
            "first": process | {"clients": [old], "at": 50},
            "rejoined": process | {"clients": [old, new], "at": 450},
            "closing": process | {"clients": [new], "at": 3590, "sends": sends},
            "released": process | {"clients": [], "at": 3650},
            "outage": [200, 350], "closedAt": 3610,
            "firstDelivery": {"sampledAt": 118}, "secondDelivery": {"sampledAt": 518},
            "initial": original | {"state": "Connected", "transport": 1, "connection": "original",
                                   "initialConnection": "original", "session": target.copy(),
                                   "armedAt": 10, "sampledAt": 40},
            "final": original | {"state": "Connected", "transport": 1, "connection": "restored",
                                 "initialConnection": "original", "session": target.copy(),
                                 "armedAt": 10, "sampledAt": 3600, "initialConnectEvents": 0,
                                 "lifecycle": [
                                     {"kind": "reconnecting", "at": 220, **original},
                                     {"kind": "reconnected", "at": 400, "connection": "restored", **original},
                                 ],
                                 "wire": [payload | {"at": at, "socket": index} for index, (payload, at)
                                          in enumerate(zip(payloads, (105, 505), strict=True), 1)],
                                 "notifications": [payload | {"at": at}
                                                   for payload, at in zip(payloads, (110, 510), strict=True)],
                                 "toasts": [{"marker": marker, "at": at}
                                            for marker, at in zip(markers, (115, 515), strict=True)]},
        }

    def test_same_page_reconnect_delivers_twice_and_releases_online_clients(self):
        check_reconnect(self.report)

    def test_mismatched_sql_session_online_or_notification_identity_is_rejected(self):
        for row in (self.report["identityReads"][0], self.report["final"]["session"],
                    self.report["first"]["clients"][0], self.report["rejoined"]["clients"][1],
                    self.report["closing"]["sends"][1], self.report["final"]["notifications"][1]):
            with self.subTest(row=row):
                original = row["tenantId"]
                row["tenantId"] = 500
                with self.assertRaises(VerificationError):
                    check_reconnect(self.report)
                row["tenantId"] = original

    def test_replaced_page_or_hub_and_initial_connect_events_are_rejected(self):
        for domain, changes in (
                ("report", {"navigation": 1, "logins": 1, "pagesBeforeClose": 2}),
                ("final", {"sameDocument": False, "sameHub": False, "sameEntryPoints": False,
                           "initialConnectEvents": 1})):
            for key, value in changes.items():
                with self.subTest(key=key), self.assertRaises(VerificationError):
                    sample = deepcopy(self.report)
                    (sample if domain == "report" else sample[domain])[key] = value
                    check_reconnect(sample)

    def test_missing_ordered_reconnect_callbacks_and_reused_connection_are_rejected(self):
        for change in ({"lifecycle": []}, {"lifecycle": self.report["final"]["lifecycle"][::-1]},
                       {"connection": "original"}):
            with self.subTest(change=change), self.assertRaises(VerificationError):
                sample = deepcopy(self.report)
                sample["final"].update(change)
                check_reconnect(sample)

    def test_missing_send_wire_callback_or_toast_is_rejected(self):
        for group, key in (("closing", "sends"), ("final", "wire"),
                           ("final", "notifications"), ("final", "toasts")):
            with self.subTest(key=key), self.assertRaisesRegex(VerificationError, key):
                sample = deepcopy(self.report)
                sample[group][key].pop()
                check_reconnect(sample)

    def test_repeat_after_second_toast_first_seen_and_before_final_sample_is_rejected(self):
        for group, key, timestamp in (("closing", "sends", "started"), ("final", "wire", "at"),
                                      ("final", "notifications", "at"), ("final", "toasts", "at")):
            with self.subTest(key=key), self.assertRaisesRegex(VerificationError, key):
                sample = deepcopy(self.report)
                duplicate = sample[group][key][-1] | {timestamp: 800}
                self.assertLess(sample["secondDelivery"]["sampledAt"], duplicate[timestamp])
                self.assertLess(duplicate[timestamp], sample["final"]["sampledAt"])
                sample[group][key].append(duplicate)
                check_reconnect(sample)

    def test_old_registration_remaining_or_new_missing_before_close_is_rejected(self):
        old, new = self.report["rejoined"]["clients"]
        for clients in ([old, new], [], [old]):
            with self.subTest(clients=clients), self.assertRaisesRegex(VerificationError, "关页前"):
                sample = deepcopy(self.report)
                sample["closing"]["clients"] = clients
                check_reconnect(sample)

    def test_either_registration_remaining_after_page_close_is_rejected(self):
        for client in self.report["rejoined"]["clients"]:
            with self.subTest(client=client), self.assertRaisesRegex(VerificationError, "关页后"):
                sample = deepcopy(self.report)
                sample["released"]["clients"] = [client]
                check_reconnect(sample)

    def test_replacement_host_and_old_socket_delivery_are_rejected(self):
        self.report["released"]["pid"] += 1
        with self.assertRaisesRegex(VerificationError, "同一 Host"):
            check_reconnect(self.report)
        self.report["released"]["pid"] -= 1
        self.report["final"]["wire"][1]["socket"] = 1
        with self.assertRaisesRegex(VerificationError, "WebSocket"):
            check_reconnect(self.report)
