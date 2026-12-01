# Contributing

Atlas is local-first and uses explicit tool allowlists. Keep changes small,
preserve confirmation before external writes, and never add credentials,
contacts, conversations, OAuth tokens or model weights.

Run the Python tests and lint checks plus the React lint/build checks. New tools
must document their read/write boundary and fail closed on malformed model
output. Update the security model when a change affects data retention, network
access or protected actions.
