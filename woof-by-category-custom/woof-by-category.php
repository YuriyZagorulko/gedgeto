<?php
/**
 * WOOF by Category Pro
 *
 * @package              woof-by-category-pro
 * @author               YourVendor
 * @license              GPL-2.0-or-later
 * @wordpress-plugin
 *
 * Plugin Name:          WOOF by Category Pro
 * Plugin URI:           https://example.com/plugins/woof-by-category-pro
 * Description:          WooCommerce Product Filter (WOOF) extension to display a set of filters depending on the current product category page.
 * Version:              3.2.0
 * Requires at least:    6.8
 * Requires PHP:         8.1
 * Author:               YourVendor
 * Author URI:           https://example.com
 * License:              GPL v2 or later
 * License URI:          https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain:          woof-by-category-pro
 * Domain Path:          /languages/
 * Update URI:           false
 *
 * WC requires at least: 3.0
 * WC tested up to:      10.5
 */

// phpcs:ignore Generic.Commenting.DocComment.MissingShort
/** @noinspection PhpUnused PhpUnused */

// Declare WooCommerce feature compatibility.
// Must be executed inside the 'before_woocommerce_init' action.
add_action( 'before_woocommerce_init', static function () {
	if ( ! defined( 'WC_ABSPATH' ) || ! class_exists( 'Automattic\WooCommerce\Utilities\FeaturesUtil' ) ) {
		return;
	}

	Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility(
		'custom_order_tables',
		__FILE__,
		true
	);

	Automattic\WooCommerce\Utilities\FeaturesUtil::declare_compatibility(
		'cart_checkout_blocks',
		__FILE__,
		true
	);
}, 0 );

use YourVendor\WoofByCategoryPro\Main;

// @codeCoverageIgnoreStart
if ( ! defined( 'ABSPATH' ) ) {
	exit(); // Exit if accessed directly.
}
// @codeCoverageIgnoreEnd

if ( defined( 'WBC_PRO_VERSION' ) ) {
	return;
}

/**
 * Plugin version.
 */
const WBC_PRO_VERSION = '3.2.0';

/**
 * Path to the plugin dir.
 */
const WBC_PRO_PATH = __DIR__;

/**
 * Plugin dir url.
 */
define( 'WBC_PRO_URL', untrailingslashit( plugin_dir_url( __FILE__ ) ) );

/**
 * Main plugin file.
 */
const WBC_PRO_FILE = __FILE__;

/**
 * Init plugin class on the plugin load.
 */
require_once WBC_PRO_PATH . '/src/php/Main.php';
require_once WBC_PRO_PATH . '/src/php/Settings.php';
require_once WBC_PRO_PATH . '/src/php/ImportExport.php';
require_once WBC_PRO_PATH . '/src/php/ConfigurationVersionManager.php';

/**
 * Get main class instance.
 *
 * @return Main
 */
function wbc_pro_get_instance(): Main {
	static $instance = null;

	if ( null === $instance ) {
		$instance = new Main();
		$instance->init();
	}

	return $instance;
}

wbc_pro_get_instance();
