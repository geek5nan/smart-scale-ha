"""Read a snapshot of member IDs without starting Mi Fitness member sync."""
import asyncio

from ...errors import error


class MemberQuery:
    def __init__(self, uid):
        self.uid = int(uid)
        self.wake = None
        self.pending = None
        self.sent = asyncio.Event()
        self.disconnected = asyncio.Event()

    def send_if_requested(self, reader):
        if self.pending is not None and not self.sent.is_set() and reader.step == "ready":
            reader.request_members()
            self.sent.set()

    def member(self, account, virtual):
        if self.pending is not None and self.sent.is_set() and not self.disconnected.is_set():
            self.pending.add((account, virtual))

    def detach(self):
        self.wake = None
        if self.sent.is_set():
            self.disconnected.set()

    async def read(self, call):
        if self.pending is not None:
            raise error("member_read_waiting")
        self.pending = set()
        self.sent.clear()
        self.disconnected.clear()
        try:
            if self.wake:
                self.wake()
            try:
                await asyncio.wait_for(self.sent.wait(), 90)
            except TimeoutError:
                return {"status": "no_authenticated_connection", "members": []}
            # The scale streams one ID pair per notification without a total count.
            try:
                await asyncio.wait_for(self.disconnected.wait(), 8)
            except TimeoutError:
                pass
            return {
                "status": "members_observed" if self.pending else "no_member_reply",
                "disconnected": self.disconnected.is_set(),
                "members": [
                    {"account_suffix": str(account)[-4:], "virtual_suffix": str(virtual)[-4:],
                     "is_owner": account == self.uid and virtual == 0}
                    for account, virtual in sorted(self.pending)
                ],
            }
        finally:
            self.pending = None
