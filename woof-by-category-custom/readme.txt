=== WOOF by Category Pro ===
Contributors: yourvendor
Donate link: https://example.com/donate
Tags: woof, woocommerce, product filter, categories, attributes
Requires at least: 6.8
Tested up to: 6.8
Requires PHP: 8.1
Stable tag: 3.2.0
License: GPLv2 or later
License URI: https://www.gnu.org/licenses/gpl-2.0.html

WooCommerce Product Filter (WOOF) extension to display a set of filters depending on the current product category page.

== Description ==

WOOF by Category Pro is a WooCommerce Product Filter (WOOF) extension, which allows users to set up different WOOF filters in different categories.

Plugin has Options page on the backend, to set up relationships between any WooCommerce product category and any set of WOOF filters. Only selected filters will be shown on the selected category page and its children.

It is possible to set up any number of category->filters pairs.

== Installation ==

= Minimum Requirements =

* PHP version 8.1 or greater
* MySQL version 5.5 or greater
* WooCommerce 9.0 or greater
* WooCommerce Product Filter (WOOF) plugin

= Automatic installation =

Automatic installation is the easiest option as WordPress handles the file transfers itself, and you don't need to leave your web browser. To do an automatic installation of WOOF by Category Pro, log in to your WordPress dashboard, navigate to the Plugins menu and click Add New.

In the search field, type "WOOF by Category Pro" and click Search Plugins. Once you've found our plugin, you can install it by simply clicking "Install Now".

= Manual installation =

The manual installation method involves downloading our plugin and uploading it to your webserver via your favourite FTP application.

= Updating =

Automatic updates should work like a charm; as always though, ensure you back up your site just in case.

== Frequently Asked Questions ==

= How to use additional product taxonomies, not only product_cat?

Add this code to your theme's `functions.php` file:

`
function wbc_product_categories_filter( $categories ) {
	return array_merge( $categories, [ 'tax-1', 'tax-2' ] );
}

add_filter( 'wbc_product_categories', 'wbc_product_categories_filter' );
`

where `tax-1`, `tax-2`, are additional product taxonomies to use with the plugin.

= Where can I get support or talk to other users? =

If you get stuck, you can ask for help in the WOOF by Category Pro Plugin Forum.

== Changelog ==

= 3.2.0 =
* Complete custom rebranding.
* Tested with WordPress 6.8.
* Tested with WooCommerce 10.5.
* PHP 8.1+ required.

= Upgrade Notice =

= 3.2.0 =
Major rebranding. Settings are preserved automatically.