from channels.generic.websocket import AsyncJsonWebsocketConsumer


class CivicUpdatesConsumer(AsyncJsonWebsocketConsumer):
    """Real-time authenticated stream for live complaint, assignment, and alert events."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.joined_groups = [f"user_{user.id}"]
        if user.role == "ADMIN":
            self.joined_groups.append("admins")
        if user.department_id and user.role in ("DEPARTMENT_HEAD", "OFFICER"):
            self.joined_groups.append(f"dept_{user.department_id}")

        for grp in self.joined_groups:
            await self.channel_layer.group_add(grp, self.channel_name)

        await self.accept()
        await self.send_json({"event": "connected", "user_id": user.id, "role": user.role})

    async def disconnect(self, close_code):
        for grp in getattr(self, "joined_groups", []):
            await self.channel_layer.group_discard(grp, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("action") == "ping":
            await self.send_json({"event": "pong"})

    async def civic_event(self, event):
        await self.send_json({
            "event": event.get("event"),
            "payload": event.get("payload", {}),
        })
