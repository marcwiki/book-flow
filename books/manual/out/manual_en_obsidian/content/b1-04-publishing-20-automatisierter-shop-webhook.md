---
title: "Automatisierter Shop-Webhook"
source_file: 04_publishing.typ
level: 2
role: leaf
lang: en
cssclasses:
  - book-pdf-look
licensed_to: "Max Muster"
license_id: "4182976776E9"
---

<h2 id="h2-shop-webhook-cl-numbered" class="numbered"><span class="number">20.</span><span class="text">Automatisierter Shop-Webhook</span></h2>

^h2-shop-webhook-cl-numbered

<p class="first-normal wide typst-dropcap-par">Für den vollautomatischen Verkauf ohne manuelle Zwischenschritte stellt Book-Flow einen FastAPI-Webhook (`source.interfaces.webhook_server`) bereit. Eingehende Bestellungen aus Online-Shops (z. B. Shopify, WooCommerce oder Stripe) werden per HMAC-SHA256-Signatur verifiziert, lösen im Hintergrund den personalisierten Build aus und stellen das fertige ZIP-Bundle in rund einer Sekunde zur Auslieferung bereit.</p>

^p-webhook-1

<div class="summary-box typst-summary-box"><span class="title">Fazit für Verlage:</span><span class="text">Book-Flow verbindet traditionelle Buchsatz-Ästhetik mit moderner Software-Automatisierung – ohne Lizenzkosten, ohne Herstellerabhängigkeit und mit voller Kontrolle über alle Produktionsdaten.</span></div>

^box-verlag-summary
