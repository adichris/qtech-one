# External integration configuration

The application can run locally without these services. No live service connection is represented as configured.

**Use Settings & connections in the dashboard (organisation owners only).** Shopping/Legacy links take effect immediately. Enabled SMTP feeds password recovery. Approved hostnames feed this organisation's source importer; source page URLs are then added under Price directory. WiFi and hosting details are saved for setup but require their actual adapter/infrastructure. Passwords and API keys are encrypted and hidden. Set the server master encryption key once, as documented in README.

| Integration | What is implemented | Information required to connect |
|---|---|---|
| Shopping / Oscar | Configured HTTPS entry plus optional referral query parameter/code | Production URL; agreed parameter/code convention. Commission processing, signed token exchange and shared identity need a separate contract |
| Legacy | Manager-configured HTTPS platform entry | Production URL |
| Email | Django SMTP settings; password reset flow | Host, port, TLS choice, sender, credentials, deliverability configuration |
| Price websites | Approved-host JSON-LD import, robots checks, hourly worker, history/error status | Approved product-page URLs, source permission, supported markup; custom adapter if needed |
| WiFi / Proxy Classroom | Booking, cancellations, capacity, attendance | Controller/RADIUS vendor, API contract and credentials; access-duration/billing policy |
| Hosting | Docker, PostgreSQL, private storage, Caddy scaffold | Host access, domain/DNS, secrets, resource sizing, backups, monitoring |
| SSO | Local shared account plus authenticator MFA | OIDC/SAML provider, client registration, claims and membership mapping policy; SSO adapter still needed |
| Payments | Quotation approval | Gateway, currency/fees, webhook contract, refund and accounting rules; gateway integration still needed |

Enter supported service secrets in dedicated dashboard fields. Keep the master encryption key and infrastructure secrets in deployment secret storage. Do not put credentials in URLs, notes, source archives, or screenshots. Invitations are shared manually; no automatic invitation email is sent. Notifications are in-app.
