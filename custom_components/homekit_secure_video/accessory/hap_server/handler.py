"""HAP request handler that answers an unauthenticated pairing request."""

from pyhap.hap_handler import HAP_TLV_STATES, HAPServerHandler


class HomeKitSecureVideoHapServerHandler(HAPServerHandler):
    """
    HAP request handler that answers an unauthenticated pairing request.

    HAP-python asserts that the connection has been verified before handling
    `/pairings`, one line above the check meant to reject it. A controller
    that asks to add a pairing on an unverified connection therefore gets a
    500 instead of the authentication error the spec calls for, and iOS gives
    up on adding the home hub — which is what Secure Video recording runs on.
    """

    def handle_pairings(self) -> None:
        """Reject the request when the connection has not been verified."""
        if self.client_uuid is None:
            self._send_authentication_error_tlv_response(HAP_TLV_STATES.M2)
            return
        super().handle_pairings()
