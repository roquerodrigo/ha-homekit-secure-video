"""What a paired controller reads and writes, without the connection."""

import json
from uuid import uuid4

from pyhap import tlv

from . import live_view_requests

PEER = ("192.0.2.20", 50000)


class Controller:
    """A controller that finds everything by type, as HomeKit does."""

    def __init__(self, driver):
        self._driver = driver

    @property
    def accessory(self):
        return json.loads(json.dumps(self._driver.get_accessories()))["accessories"][0]

    def iid(self, service_type, characteristic_type, position=0):
        return [
            characteristic["iid"]
            for service in self.accessory["services"]
            for characteristic in service["characteristics"]
            if service["type"] == service_type
            and characteristic["type"] == characteristic_type
        ][position]

    def write(self, *writes):
        """Write ``(service type, characteristic type, value)`` in one request."""
        return self._driver.set_characteristics(
            {
                "characteristics": [
                    {
                        "aid": 1,
                        "iid": self.iid(service_type, characteristic_type),
                        "value": value,
                    }
                    for service_type, characteristic_type, value in writes
                ]
            },
            PEER,
        )

    def read(self, *characteristics):
        answer = self._driver.get_characteristics(
            [f"1.{self.iid(*types)}" for types in characteristics]
        )
        return [item.get("value") for item in answer["characteristics"]]

    def set_up_endpoints(self):
        """Negotiate where a live view goes, and return its session."""
        session = uuid4()
        self.write(("110", "118", live_view_requests.endpoints(session)))
        return session

    def start_live_view(self, session):
        self.write(("110", "117", live_view_requests.start(session)))

    def stop_live_view(self, session):
        self.write(("110", "117", live_view_requests.stop(session)))

    @property
    def live_view_is_available(self):
        """Whether the first of the live view slots is free."""
        [status] = self.read(("110", "120"))
        return tlv.decode(status, from_base64=True)[b"\x01"] == b"\x00"
