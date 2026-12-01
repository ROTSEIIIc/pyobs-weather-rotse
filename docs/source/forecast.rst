Forecast page
#############

The **Forecast** page embeds external pages, such as a forecast map, a provider's weather forecast widget or a
satellite view, two per row on wide screens, each with its title, its source and an *open* link to the full page.
It appears in the sidebar as soon as at least one active embed is configured.

Unlike the :doc:`allsky` images, pyobs-weather never fetches these pages: each one is an iframe that the
observer's browser loads straight from the provider. So

* the server needs no internet access for this page, but the viewer does,
* the provider must allow its page to be framed. Use the provider's official embed or widget URL (for example
  ``https://embed.windy.com/embed.html?...``); most normal pages refuse to be framed and stay empty, and
* an embed can change or stop working whenever the provider changes it. The *open* link always works.

Check each provider's terms before embedding it; some ask for an attribution, which can go in the description.

Configuration
*************

In the admin panel, under *Weather → Forecast embeds*:

``name``
    Title shown above the embed.
``url``
    The embed or widget URL. Must start with ``https://``.
``link_url`` (optional)
    The page the *open* link goes to, e.g. the provider's full site. Defaults to ``url``.
``height``
    Height of the frame in pixels, 150 to 2000 (default 380).
``full_width``
    Use the full page width; otherwise two embeds share a row on wide screens (default).
``description`` (optional)
    Text below the embed, e.g. the provider's attribution.
``order``, ``active``
    Position on the page (ascending) and whether the embed is shown.

The frames are sandboxed: they may run scripts and open links in new tabs, but cannot navigate the
pyobs-weather page itself.
