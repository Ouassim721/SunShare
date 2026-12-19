-- Serveur XMPP de démonstration pour les agents SPADE de SunShare.
-- Local uniquement (port publié sur 127.0.0.1) : les agents créent leur compte eux-mêmes.
modules_enabled = { "disco", "roster", "saslauth", "tls", "ping", "register", "time", "version" }
allow_registration = true
c2s_require_encryption = false
allow_unencrypted_plain_auth = false
authentication = "internal_hashed"
storage = "memory"
log = { warn = "*console" }
VirtualHost "localhost"
