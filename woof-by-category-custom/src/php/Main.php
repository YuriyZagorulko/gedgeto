<?php
/**
 * Main class file.
 *
 * @package woof-by-category-pro
 */

namespace YourVendor\WoofByCategoryPro;

use Automattic\WooCommerce\Utilities\FeaturesUtil;
use WP_Term;

/**
 * Main class.
 *
 * @class Main
 */
class Main {
	/**
	 * Plugin base option name.
	 *
	 * @var string
	 */
	const OPTION_NAME = 'woof_by_category_settings';

	/**
	 * Admin screen id.
	 *
	 * @var string
	 */
	const SCREEN_ID = 'settings_page_wbc-pro';

	/**
	 * Plugin cache group.
	 *
	 * @var string
	 */
	const CACHE_GROUP = __CLASS__;

	/**
	 * Global filters option name.
	 *
	 * @var string
	 */
	const GLOBAL_FILTERS_OPTION_NAME = 'woof_by_category_global_filters';

	/**
	 * Required plugins.
	 *
	 * @var array
	 */
	protected $required_plugins = [];

	/**
	 * Plugin options.
	 *
	 * @var array
	 */
	private $options;

	/**
	 * Order of product categories.
	 *
	 * @var array
	 */
	private $product_cat_order;

	/**
	 * Woof_By_Category constructor.
	 */
	public function __construct() {
		$this->required_plugins = [
			[
				'plugin' => 'woocommerce/woocommerce.php',
				'name'   => 'WooCommerce',
				'slug'   => 'woocommerce',
				'class'  => 'WooCommerce',
				'active' => false,
			],
			[
				'plugin' => 'woocommerce-products-filter/index.php',
				'name'   => 'WooCommerce Product Filter',
				'slug'   => 'woocommerce-products-filter',
				'class'  => 'WOOF',
				'active' => false,
			],
		];
	}

	/**
	 * Init plugin.
	 */
	public function init() {
		wp_cache_add_non_persistent_groups( [ self::CACHE_GROUP ] );

		$this->init_hooks();
	}

	/**
	 * Init hooks.
	 */
	protected function init_hooks() {
		// Admin hooks: always registered so the settings page is always accessible.
		add_action( 'admin_init', [ $this, 'register_settings' ] );
		add_action( 'admin_init', [ $this, 'check_requirements' ] );
		add_action( 'admin_init', [ $this, 'handle_import_export_actions' ] );
		$settings_page = new SettingsPage( $this );

		add_action( 'admin_menu', [ $this, 'add_settings_page' ] );
		add_filter(
			'plugin_action_links_' . plugin_basename( constant( 'WBC_PRO_FILE' ) ),
			[ $this, 'add_settings_link' ]
		);
		add_action( 'plugins_loaded', [ $this, 'wbc_load_textdomain' ] );
		add_action( 'admin_enqueue_scripts', [ $this, 'admin_enqueue_scripts' ] );
		add_filter( 'admin_footer_text', [ $this, 'admin_footer_text' ] );
		add_filter( 'update_footer', [ $this, 'update_footer' ], PHP_INT_MAX );

		// WOOF integration hook - fires during shortcode rendering.
		add_filter( 'woof_modify_settings_before_action', [ $this, 'wbc_modify_settings_before_action' ], 10, 2 );

		// Filter shortcode args to modify $args['taxonomies'] based on allowed filters.
		// This is needed because HUSKY builds $args['taxonomies'] BEFORE our settings filter runs.
		add_filter( 'woof_filter_shortcode_args', [ $this, 'wbc_filter_shortcode_args' ], 10, 1 );

		add_filter(
			'woof_print_content_before_search_form',
			[ $this, 'woof_print_content_before_search_form_filter' ],
			- PHP_INT_MAX
		);

		add_filter(
			'woof_sort_terms_before_out',
			[ $this, 'woof_sort_terms_before_out_filter' ],
			- PHP_INT_MAX
		);
	}

	/**
	 * Add pre_option filter for plugin options.
	 */
	private function add_pre_option_filter() {
		add_filter( 'pre_option_' . self::OPTION_NAME, [ $this, 'wbc_pre_option_woof_by_category_settings' ] );
	}

	/**
	 * Add pre_update_option filter for plugin options.
	 */
	private function add_pre_update_option_filter() {
		add_filter(
			'pre_update_option_' . self::OPTION_NAME,
			[ $this, 'wbc_pre_update_option_woof_by_category_settings' ],
			10,
			2
		);
	}

	/**
	 * Add filters to get and update plugin options.
	 */
	private function add_option_filters() {
		$this->add_pre_option_filter();
		$this->add_pre_update_option_filter();
	}

	/**
	 * Remove pre_option filter for plugin options.
	 */
	private function remove_pre_option_filter() {
		remove_filter( 'pre_option_' . self::OPTION_NAME, [ $this, 'wbc_pre_option_woof_by_category_settings' ] );
	}

	/**
	 * Remove pre_update_option filter for plugin options.
	 */
	private function remove_pre_update_option_filter() {
		remove_filter(
			'pre_update_option_' . self::OPTION_NAME,
			[ $this, 'wbc_pre_update_option_woof_by_category_settings' ]
		);
	}

	/**
	 * Remove filters to get and update plugin options.
	 */
	private function remove_option_filters() {
		$this->remove_pre_option_filter();
		$this->remove_pre_update_option_filter();
	}

	/**
	 * Filter get_option() of plugin settings to get value for the current language.
	 * Pass through if WPML or Polylang is not active.
	 *
	 * @return mixed Settings for the current WPML language.
	 */
	public function wbc_pre_option_woof_by_category_settings() {
		$lang       = $this->get_current_language();
		$lang_value = get_option( self::OPTION_NAME . '_' . $lang );

		if ( ! $lang_value ) {
			$this->remove_pre_option_filter();
			$value = get_option( self::OPTION_NAME );

			$this->add_pre_option_filter();

			$lang_value = $this->translate_options( $value );

			update_option( self::OPTION_NAME . '_' . $lang, $lang_value );
		}

		return $lang_value;
	}

	/**
	 * Filter update_option() of plugin settings to store value for the current language.
	 * Pass through if WPML or Polylang is not active.
	 *
	 * @param mixed $value     The new, unserialized option value.
	 * @param mixed $old_value The old option value.
	 *
	 * @return mixed Settings for the current WPML language.
	 */
	public function wbc_pre_update_option_woof_by_category_settings( $value, $old_value ) {
		$lang = $this->get_current_language();

		update_option( self::OPTION_NAME . '_' . $lang, $value );

		if ( $this->get_default_language() === $lang ) {
			$this->remove_option_filters();
			update_option( self::OPTION_NAME, $value );
			$this->add_option_filters();
		}

		return $value;
	}

	/**
	 * Get the default language.
	 *
	 * @return bool|mixed|string|null
	 * @noinspection PhpUndefinedMethodInspection PhpUndefinedMethodInspection.
	 */
	protected function get_default_language() {
		if ( class_exists( 'SitePress' ) ) {
			global $sitepress;

			return $sitepress->get_default_language();
		}

		if ( class_exists( 'Polylang' ) ) {
			return 'pll_' . pll_default_language();
		}

		return null;
	}

	/**
	 * Get the current language.
	 *
	 * @return bool|mixed|string|null
	 * @noinspection PhpUndefinedMethodInspection PhpUndefinedMethodInspection.
	 */
	protected function get_current_language() {
		if ( class_exists( 'SitePress' ) ) {
			global $sitepress;

			return $sitepress->get_current_language();
		}

		if ( class_exists( 'Polylang' ) ) {
			return 'pll_' . pll_current_language();
		}

		return null;
	}

	/**
	 * Translate options for a new language.
	 *
	 * @param array|mixed $options Plugin options.
	 *
	 * @return array|mixed
	 * @noinspection PhpUnusedLocalVariableInspection PhpUnusedLocalVariableInspection.
	 */
	private function translate_options( $options ) {
		if ( ! $options ) {
			return $options;
		}

		$translated_options = [];

		foreach ( $options as $key => $group ) {
			$category = $group['category'] ?? '';

			if ( ! $category ) {
				continue;
			}

			if ( '/' === $category ) {
				$translated_options[] = $group;
			} else {
				$translated_category = $this->get_term_by_slug( $category );

				if ( $translated_category ) {
					$group['category']    = $translated_category->slug;
					$translated_options[] = $group;
				}
			}
		}

		return $translated_options;
	}

	/**
	 * Get allowed filters for current categories.
	 *
	 * Merges global filters with category-specific filters.
	 * Global filters appear before category-specific filters.
	 *
	 * @return array|null null indicates that we should not change WOOF filters.
	 */
	protected function get_allowed_filters() {
		$product_cat = $this->get_product_cat();

		if ( null === $product_cat ) {
			return null;
		}

		$cats             = explode( ',', $product_cat );
		$category_filters = $this->get_category_filters();
		$cache_key        = md5( wp_json_encode( [ $category_filters, $cats ] ) );
		$allowed_filters  = wp_cache_get( $cache_key, self::CACHE_GROUP );

		if ( false !== $allowed_filters ) {
			return $allowed_filters;
		}

		$allowed_filters = [];

		foreach ( $cats as $current_cat ) {
			$allowed_filters[] = $this->get_allowed_filters_for_single_category( $category_filters, $current_cat );
		}

		$allowed_filters = array_merge( [], ...$allowed_filters );
		$allowed_filters = array_values( array_unique( $allowed_filters ) );

		// Merge global filters with category-specific filters.
		$global_filters = $this->get_global_filters();
		if ( ! empty( $global_filters ) ) {
			$allowed_filters = array_values(
				array_unique(
					array_merge( $global_filters, $allowed_filters )
				)
			);
		}

		$allowed_filters = apply_filters( 'wbc_allowed_filters', $allowed_filters, $cats );

		wp_cache_set( $cache_key, $allowed_filters, self::CACHE_GROUP );

		return $allowed_filters;
	}

	/**
	 * Get allowed filters for the current single category.
	 *
	 * @param array  $category_filters Filters.
	 * @param string $current_cat      Current single category.
	 *
	 * @return array|mixed
	 */
	protected function get_allowed_filters_for_single_category( $category_filters, $current_cat ) {
		$allowed_filters        = [];
		$max_distance_to_parent = PHP_INT_MAX;

		foreach ( $category_filters as $filter_cat => $filters ) {
			$distance_to_parent = $this->has_parent( $filter_cat, $current_cat );

			if (
				0 <= $distance_to_parent &&
				$distance_to_parent < $max_distance_to_parent
			) {
				$max_distance_to_parent = $distance_to_parent;
				$allowed_filters        = $filters ?: [];
			}
		}

		return $allowed_filters;
	}

	/**
	 * Check if $filter_cat is a parent of $current_cat.
	 *
	 * @param string $filter_cat Category to check.
	 * @param string $current_cat Current category.
	 *
	 * @return int Distance to parent in levels or -1 if parent is not found.
	 */
	protected function has_parent( $filter_cat, $current_cat ): int {
		if ( null === $current_cat ) {
			return -1;
		}

		if ( ( '/' === $filter_cat ) && ( '/' === $current_cat ) ) {
			return 0;
		}

		$current_cat_object = $this->get_term_by_slug( $current_cat );

		if ( ! $current_cat_object ) {
			return -1;
		}

		if ( $filter_cat === $current_cat_object->slug ) {
			return 0;
		}

		$parent_id          = $current_cat_object->parent;
		$distance_to_parent = 0;

		while ( 0 !== $parent_id ) {
			++$distance_to_parent;

			$current_cat_object = get_term( $parent_id );

			if ( ! $current_cat_object || is_wp_error( $current_cat_object ) ) {
				return -1;
			}

			if ( $filter_cat === $current_cat_object->slug ) {
				return $distance_to_parent;
			}

			$parent_id = $current_cat_object->parent;
		}

		return -1;
	}

	/**
	 * Filter WOOF settings before rendering to unset WOOF filters not related to the current category.
	 *
	 * @param array $settings WOOF settings array.
	 * @param array $atts     Shortcode attributes.
	 *
	 * @return array Modified WOOF settings.
	 */
	public function wbc_modify_settings_before_action( array $settings, array $atts ): array {
		if ( ! isset( $settings['tax'] ) ) {
			return $settings;
		}

		$allowed_filters = $this->get_allowed_filters();

		if ( null === $allowed_filters ) {
			return $settings;
		}

		foreach ( $settings['tax'] as $filter => $filter_value ) {
			if ( ! in_array( $filter, $allowed_filters, true ) ) {
				unset( $settings['tax'][ $filter ] );
			}
		}

		return $settings;
	}

	/**
	 * Get product category string.
	 *
	 * @return string|null null indicates that we should not change WOOF filters.
	 */
	protected function get_product_cat() {
		global $wp_query;

		$product_cat = $this->get_category_from_woof();

		if ( null === $product_cat || $product_cat ) {
			return $product_cat;
		}

		// Check query vars for taxonomy/term (WOOF SEO URLs populate these).
		$taxonomy = $wp_query->query_vars['taxonomy'] ?? null;
		$term     = $wp_query->query_vars['term'] ?? null;

		if ( 'product_cat' === $taxonomy && $term ) {
			return $term;
		}

		if ( isset( $wp_query->query_vars['product_cat'] ) ) {
			return $wp_query->query_vars['product_cat'];
		}

		if ( is_tax() ) {
			$slug = $this->get_current_taxonomy_slug();

			if ( $slug ) {
				return $slug;
			}
		}

		if ( is_shop() || is_product() ) {
			return '/';
		}

		return null;
	}

	/**
	 * Get slug of current taxonomy.
	 *
	 * @return string
	 */
	private function get_current_taxonomy_slug(): string {
		$obj = get_queried_object();

		if ( null === $obj ) {
			return '';
		}

		if ( ! isset( $obj->taxonomy ) ) {
			return '';
		}

		$current_taxonomy = get_taxonomy( $obj->taxonomy );

		if ( false === $current_taxonomy ) {
			return '';
		}

		$object_types = $current_taxonomy->object_type;

		if ( ! empty( $object_types ) && in_array( 'product', $object_types, true ) ) {
			return $obj->slug;
		}

		return '';
	}

	/**
	 * Get product_cat from WOOF POST/GET variables.
	 *
	 * @return string|false|null
	 * False indicates that no category from WOOF was found.
	 * Null indicates that we should not change WOOF filters.
	 */
	protected function get_category_from_woof() {
		// phpcs:disable WordPress.Security.NonceVerification.Missing
		if ( isset( $_POST['action'] ) && 'woof_draw_products' === $_POST['action'] ) {
			$link = isset( $_POST['link'] ) ? sanitize_text_field( wp_unslash( $_POST['link'] ) ) : '';
			parse_str( wp_parse_url( $link, PHP_URL_QUERY ), $query_arr );
			$cat = $query_arr['product_cat'] ?? false;

			if ( $cat ) {
				return $cat;
			}

			$link_path = wp_parse_url( $link, PHP_URL_PATH );
			$shop_path = wp_parse_url( wc_get_page_permalink( 'shop' ), PHP_URL_PATH );

			if ( $link_path === $shop_path ) {
				return '/';
			}
		}
		// phpcs:enable WordPress.Security.NonceVerification.Missing

		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		$swoof = isset( $_GET['swoof'] ) && sanitize_text_field( wp_unslash( $_GET['swoof'] ) );

		if ( $swoof ) {
			$cat = isset( $_GET['product_cat'] ) ? sanitize_text_field( wp_unslash( $_GET['product_cat'] ) ) : false;

			if ( $cat ) {
				return $cat;
			}
		}
		// phpcs:enable WordPress.Security.NonceVerification.Recommended

		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		$really_curr_tax = isset( $_GET['really_curr_tax'] ) ? sanitize_text_field( wp_unslash( $_GET['really_curr_tax'] ) ) : '';

		if ( $really_curr_tax ) {
			$really_curr_tax = explode( '-', $really_curr_tax, 2 );

			if ( count( $really_curr_tax ) < 2 ) {
				return false;
			}

			$term = get_term( (int) $really_curr_tax[0], $really_curr_tax[1] );

			if ( ! is_wp_error( $term ) ) {
				return $term->slug;
			}
		}
		// phpcs:enable WordPress.Security.NonceVerification.Recommended

		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		// phpcs:disable WordPress.Security.ValidatedSanitizedInput.MissingUnslash
		// phpcs:disable WordPress.Security.ValidatedSanitizedInput.InputNotSanitized
		if ( isset( $_REQUEST['woof_shortcode_txt'] ) ) {
			if ( false !== strpos( $_REQUEST['woof_shortcode_txt'], "sid='widget'" ) ) {
				return false;
			}

			if ( false !== strpos( $_REQUEST['woof_shortcode_txt'], "sid='auto_shortcode'" ) ) {
				return false;
			}

			if ( isset( $_REQUEST['additional_taxes'] ) ) {
				return $this->expand_additional_taxes( $_REQUEST['additional_taxes'] );
			}
		}
		// phpcs:enable WordPress.Security.ValidatedSanitizedInput.InputNotSanitized
		// phpcs:enable WordPress.Security.ValidatedSanitizedInput.MissingUnslash
		// phpcs:enable WordPress.Security.NonceVerification.Recommended

		return false;
	}

	/**
	 * Expand additional taxes and return the first tax from it.
	 *
	 * @param string $additional_taxes Additional taxonomies.
	 *
	 * @return array|mixed
	 */
	protected function expand_additional_taxes( $additional_taxes ) {
		if ( ! $additional_taxes ) {
			return false;
		}

		$additional_taxes_array = explode( '+', $additional_taxes );

		$slugs = [];

		foreach ( $additional_taxes_array as $taxes ) {
			$taxes = explode( ':', $taxes );

			if ( 2 !== count( $taxes ) ) {
				continue;
			}

			$tax_slug  = $taxes[0];
			$tax_terms = explode( ',', $taxes[1] );

			foreach ( $tax_terms as $term_id ) {
				$term = get_term( (int) $term_id, $tax_slug );

				if ( ! is_wp_error( $term ) ) {
					$slugs[] = $term->slug;
				}
			}
		}

		return empty( $slugs ) ? false : $slugs[0];
	}

	/**
	 * Get category filters.
	 *
	 * @return array
	 * @noinspection PhpUnusedLocalVariableInspection PhpUnusedLocalVariableInspection.
	 */
	protected function get_category_filters(): array {
		$category_filters = wp_cache_get( __METHOD__, self::CACHE_GROUP );

		if ( false !== $category_filters ) {
			return $category_filters;
		}

		$category_filters = [];

		$options = get_option( self::OPTION_NAME );

		if ( $options ) {
			foreach ( $options as $key => $group ) {
				$category = $group['category'] ?? '';

				if ( ! $category ) {
					continue;
				}

				$category_filters[ $category ] = isset( $group['filters'] ) ? array_values( $group['filters'] ) : null;
			}
		}

		wp_cache_set( __METHOD__, $category_filters, self::CACHE_GROUP );

		return $category_filters;
	}

	/**
	 * Print script before WOOF form filter to change js object 'woof_current_values'.
	 *
	 * @param string|mixed $content Content.
	 */
	public function woof_print_content_before_search_form_filter( $content ): string {
		$content         = (string) $content;
		$allowed_filters = $this->get_allowed_filters();

		if ( null === $allowed_filters ) {
			return $content;
		}

		$keys_to_delete = [];

		// phpcs:disable WordPress.Security.NonceVerification.Recommended
		foreach ( $_GET as $key => $value ) {
			$key = filter_var( $key, FILTER_SANITIZE_FULL_SPECIAL_CHARS );

			if (
				false !== strpos( $key, 'pa_' ) &&
				! in_array( $key, $allowed_filters, true )
			) {
				$keys_to_delete[] = $key;
			}
		}
		// phpcs:enable WordPress.Security.NonceVerification.Recommended

		if ( ! $keys_to_delete ) {
			return $content;
		}

		$wbf_script = '<script>';

		foreach ( $keys_to_delete as $key ) {
			$wbf_script .= 'delete woof_current_values["' . esc_html( $key ) . '"]; ';
		}

		$wbf_script .= 'jQuery(document).ready(function($){ woof_get_submit_link(); })';
		$wbf_script .= '</script>';

		return $wbf_script . $content;
	}

	/**
	 * Filter terms before output.
	 *
	 * @param array|mixed $terms Terms.
	 *
	 * @return array
	 */
	public function woof_sort_terms_before_out_filter( $terms ): array {
		$terms           = (array) $terms;
		$allowed_filters = $this->get_allowed_filters();

		if ( null === $allowed_filters ) {
			return $terms;
		}

		$allowed_filters = $allowed_filters ?: [];

		foreach ( $terms as $id => $term ) {
			$taxonomy = $term['taxonomy'] ?? '';

			if ( ! in_array( $taxonomy, $allowed_filters, true ) ) {
				unset( $terms[ $id ] );
			}
		}

		return $terms;
	}

	/**
	 * Load plugin text domain.
	 */
	public function wbc_load_textdomain() {
		load_plugin_textdomain(
			'woof-by-category-pro',
			false,
			dirname( plugin_basename( constant( 'WBC_PRO_FILE' ) ) ) . '/languages/'
		);
	}

	/**
	 * Add the settings page to the menu.
	 */
	public function add_settings_page() {
		$parent_slug = 'options-general.php';
		$page_title  = __( 'WOOF by Category Pro', 'woof-by-category-pro' );
		$menu_title  = __( 'WOOF by Category Pro', 'woof-by-category-pro' );
		$capability  = 'manage_options';
		$menu_slug   = 'wbc-pro';

		add_submenu_page( $parent_slug, $page_title, $menu_title, $capability, $menu_slug, [ $this, 'render_settings_page' ] );
	}

	/**
	 * Render the settings page with tab navigation.
	 */
	public function render_settings_page() {
		$current_tab = $this->get_current_tab();
		?>
		<div class="wrap wbc-settings-wrap">
			<h2><?php echo esc_html( __( 'WOOF by Category Pro', 'woof-by-category-pro' ) ); ?></h2>
			<?php $this->render_tabs( $current_tab ); ?>
			<?php
			if ( 'import-export' === $current_tab ) {
				$import_export = new ImportExport( $this );
				$import_export->render_import_export_page();
			} else {
				$settings_page = new SettingsPage( $this );
				$settings_page->render();
			}
			?>
		</div>
		<?php
	}

	/**
	 * Get the current active tab.
	 *
	 * @return string
	 */
	private function get_current_tab(): string {
		return isset( $_GET['tab'] ) && 'import-export' === $_GET['tab'] ? 'import-export' : 'settings'; // phpcs:ignore WordPress.Security.NonceVerification.Recommended
	}

	/**
	 * Render admin tabs.
	 *
	 * @param string $active_tab Active tab slug.
	 */
	private function render_tabs( string $active_tab ): void {
		$tabs = [
			'settings'      => __( 'Settings', 'woof-by-category-pro' ),
			'import-export' => __( 'Import / Export', 'woof-by-category-pro' ),
		];

		$page = 'wbc-pro';
		?>
		<nav class="nav-tab-wrapper">
			<?php foreach ( $tabs as $tab_key => $tab_label ) : ?>
				<a href="<?php echo esc_url( admin_url( 'options-general.php?page=' . $page . '&tab=' . $tab_key ) ); ?>"
					class="nav-tab <?php echo $active_tab === $tab_key ? 'nav-tab-active' : ''; ?>">
					<?php echo esc_html( $tab_label ); ?>
				</a>
			<?php endforeach; ?>
		</nav>
		<?php
	}

	/**
	 * Register plugin settings with WordPress.
	 */
	public function register_settings(): void {
		register_setting( 'wbc_pro_group', self::OPTION_NAME );

		// Merge submitted categories with existing data to preserve all pages.
		add_filter(
			'pre_update_option_' . self::OPTION_NAME,
			[ $this, 'merge_category_settings' ],
			10,
			2
		);

		// Save global filters when submitted as part of the settings form.
		add_action( 'admin_init', [ $this, 'save_global_filters_from_form' ], 20 );

		// Invalidate category-filters cache immediately after settings are saved.
		add_action(
			'updated_option_' . self::OPTION_NAME,
			[ $this, 'invalidate_cache_after_save' ]
		);

		// Invalidate category-filters cache immediately after global filters are saved.
		add_action(
			'updated_option_' . self::GLOBAL_FILTERS_OPTION_NAME,
			[ $this, 'invalidate_cache_after_global_save' ]
		);
	}

	/**
	 * Save global filters from the settings form submission.
	 *
	 * Runs when the main settings form is submitted to capture and persist
	 * the global filters selection independently of category filters.
	 */
	public function save_global_filters_from_form(): void {
		if ( ! isset( $_POST['option_page'] ) || 'wbc_pro_group' !== $_POST['option_page'] ) {
			return;
		}

		if ( ! current_user_can( 'manage_options' ) ) {
			return;
		}

		// Verify nonce (WordPress settings API handles this via settings_fields).
		if ( ! isset( $_POST['_wpnonce'] ) || ! wp_verify_nonce( sanitize_key( $_POST['_wpnonce'] ), 'wbc_pro_group-options' ) ) {
			return;
		}

		$global_filters = isset( $_POST['woof_by_category_global_filters'] ) && is_array( $_POST['woof_by_category_global_filters'] )
			? array_map( 'sanitize_text_field', wp_unslash( $_POST['woof_by_category_global_filters'] ) )
			: [];

		$this->set_global_filters( $global_filters );
	}

	/**
	 * Merge submitted settings with existing to preserve all categories across pagination.
	 *
	 * For every category included in the submitted form: the submitted category
	 * completely replaces the previously stored version. For every category not
	 * submitted (for example because of pagination): the previous version is kept.
	 *
	 * @param mixed $new_value The new, unserialized option value.
	 * @param mixed $old_value The old option value.
	 *
	 * @return array Merged settings.
	 */
	public function merge_category_settings( $new_value, $old_value ) {
		// TEMP DEBUG: Log the submitted payload.
		error_log( 'WBC DEBUG merge_category_settings - new_value (POST): ' . print_r( $new_value, true ) );

		if ( ! is_array( $new_value ) ) {
			return $new_value;
		}

		// Ensure old_value is an array.
		$old_value = is_array( $old_value ) ? $old_value : [];

		// Build a lookup of submitted category entries keyed by category slug.
		$submitted = [];
		foreach ( $new_value as $group ) {
			$category = $group['category'] ?? '';

			if ( '' === $category ) {
				continue;
			}

			// The submitted group is the complete truth for this category:
			// if filters was not sent, it means the category has zero selected filters.
			if ( ! isset( $group['filters'] ) ) {
				$group['filters'] = [];
			}

			$submitted[ $category ] = $group;
		}

		// Start with submitted categories (they are the source of truth).
		$merged = $submitted;

		// Fold in old categories that were NOT submitted (survived across pagination).
		foreach ( $old_value as $group ) {
			$category = $group['category'] ?? '';

			if ( '' === $category || isset( $group['category'], $submitted[ $category ] ) ) {
				continue;
			}

			$merged[ $category ] = $group;
		}

		// Return re-indexed array.
		return array_values( $merged );
	}

	/**
	 * Is current admin screen the plugin options screen.
	 *
	 * @return bool
	 */
	private function is_wbc_options_screen(): bool {
		if ( ! function_exists( 'get_current_screen' ) ) {
			return false;
		}

		$current_screen = get_current_screen();

		if ( ! $current_screen ) {
			return false;
		}

		return 'options' === $current_screen->id || self::SCREEN_ID === $current_screen->id;
	}

	/**
	 * Check plugin requirements. If not met, show message and deactivate the plugin.
	 */
	public function check_requirements() {
		if ( ! $this->requirements_met() ) {
			add_action( 'admin_notices', [ $this, 'show_plugin_not_found_notice' ] );

			if ( is_plugin_active( plugin_basename( constant( 'WBC_PRO_FILE' ) ) ) ) {
				deactivate_plugins( plugin_basename( constant( 'WBC_PRO_FILE' ) ) );

				// phpcs:disable WordPress.Security.NonceVerification.Recommended
				if ( isset( $_GET['activate'] ) ) {
					unset( $_GET['activate'] );
				}
				// phpcs:enable WordPress.Security.NonceVerification.Recommended

				add_action( 'admin_notices', [ $this, 'show_deactivate_notice' ] );
			}
		}
	}

	/**
	 * Check if plugin requirements met.
	 *
	 * @return bool Requirements met.
	 * @noinspection PhpIncludeInspection PhpIncludeInspection.
	 */
	private function requirements_met(): bool {
		$all_active = true;

		include_once ABSPATH . 'wp-admin/includes/plugin.php';

		foreach ( $this->required_plugins as $key => $required_plugin ) {
			if ( is_plugin_active( $required_plugin['plugin'] ) ) {
				$this->required_plugins[ $key ]['active'] = true;
			} else {
				$all_active = false;
			}
		}

		return $all_active;
	}

	/**
	 * Show required plugins not found a message.
	 */
	public function show_plugin_not_found_notice() {
		$message       = __( 'WOOF by Category Pro plugin requires the following plugins installed and activated: ', 'woof-by-category-pro' );
		$message_parts = [];

		foreach ( $this->required_plugins as $key => $required_plugin ) {
			if ( ! $required_plugin['active'] ) {
				$href            = '/wp-admin/plugin-install.php?tab=plugin-information&plugin=';
				$href           .= $required_plugin['slug'] . '&TB_iframe=true&width=640&height=500';
				$message_parts[] = '<em><a href="' . $href . '" class="thickbox">' . $required_plugin['name'] . '</a></em>';
			}
		}

		$count = count( $message_parts );

		foreach ( $message_parts as $key => $message_part ) {
			if ( 0 !== $key ) {
				$message .= ( ( $count - 1 ) === $key ) ? ' and ' : ', ';
			}
			$message .= $message_part;
		}

		$message .= '.';

		$this->admin_notice( $message, 'notice notice-error is-dismissible' );
	}

	/**
	 * Show a notice to inform the user that the plugin has been deactivated.
	 */
	public function show_deactivate_notice() {
		$this->admin_notice( __( 'WOOF by Category Pro plugin has been deactivated.', 'woof-by-category-pro' ), 'notice notice-info is-dismissible' );
	}

	/**
	 * Show admin notice.
	 *
	 * @param string $message    Message to show.
	 * @param string $class_name Message class.
	 */
	private function admin_notice( $message, $class_name ) {
		?>
		<div class="<?php echo esc_attr( $class_name ); ?>">
			<p><?php echo wp_kses_post( $message ); ?></p>
		</div>
		<?php
	}

	/**
	 * Get term by slug in all taxonomies.
	 *
	 * @param string $slug Term slug.
	 *
	 * @return WP_Term|false
	 */
	private function get_term_by_slug( $slug ) {
		$taxonomies = $this->get_taxonomies();

		foreach ( $taxonomies as $taxonomy ) {
			$current_cat_object = get_term_by( 'slug', $slug, $taxonomy );

			if ( $current_cat_object ) {
				return $current_cat_object;
			}
		}

		return false;
	}

	/**
	 * Get taxonomies to use.
	 *
	 * @return array
	 */
	private function get_taxonomies(): array {
		return (array) apply_filters( 'wbc_product_categories', [ 'product_cat' ] );
	}

	/**
	 * Get WOOF filters with labels.
	 *
	 * @return array [tax => label]
	 */
	public function get_woof_filters(): array {
		$filters = [];

		$woof_settings = get_option( 'woof_settings' );

		if ( isset( $woof_settings['tax'] ) ) {
			foreach ( $woof_settings['tax'] as $tax => $value ) {
				$taxonomy = get_taxonomy( $tax );

				if ( $taxonomy && isset( $taxonomy->labels->singular_name ) ) {
					$label           = $taxonomy->labels->singular_name;
					$filters[ $tax ] = $label;
				}
			}
		}

		return $filters;
	}

	/**
	 * Get global filters.
	 *
	 * Global filters are displayed on every product category page.
	 *
	 * @return array Array of filter slugs.
	 */
	public function get_global_filters(): array {
		$global_filters = get_option( self::GLOBAL_FILTERS_OPTION_NAME, [] );

		if ( ! is_array( $global_filters ) ) {
			return [];
		}

		return $global_filters;
	}

	/**
	 * Save global filters.
	 *
	 * @param array $filters Array of filter slugs.
	 */
	public function set_global_filters( array $filters ): void {
		$filters = array_values( array_unique( $filters ) );
		update_option( self::GLOBAL_FILTERS_OPTION_NAME, $filters, false );
	}

	/**
	 * Invalidate plugin caches after category settings have been saved.
	 */
	public function invalidate_cache_after_save(): void {
		wp_cache_delete( __METHOD__, self::CACHE_GROUP );
		wp_cache_delete( 'get_category_filters', self::CACHE_GROUP );
		wp_cache_flush_group( self::CACHE_GROUP );
	}

	/**
	 * Invalidate category-filters cache immediately after global filters are saved.
	 */
	public function invalidate_cache_after_global_save(): void {
		$this->invalidate_cache_after_save();
	}

	/**
	 * Add link to plugin setting page on plugins page.
	 *
	 * @param array|mixed $links Plugin action links.
	 *
	 * @return array Plugin links
	 */
	public function add_settings_link( $links ): array {
		$action_links = [
			'settings' =>
				'<a href="' . admin_url( 'admin.php?page=wbc-pro' ) . '" aria-label="' .
				esc_attr__( 'View WOOF by Category Pro settings', 'woof-by-category-pro' ) . '">' .
				esc_html__( 'Settings', 'woof-by-category-pro' ) . '</a>',
		];

		return array_merge( $action_links, (array) $links );
	}

	/**
	 * Enqueue plugin scripts.
	 */
	public function admin_enqueue_scripts() {
		wp_enqueue_style(
			'wbc-pro-admin',
			constant( 'WBC_PRO_URL' ) . '/assets/css/woof-by-category-admin.css',
			[],
			constant( 'WBC_PRO_VERSION' )
		);

		$screen = get_current_screen();

		if ( $screen && self::SCREEN_ID === $screen->id ) {
			$settings_page = new SettingsPage( $this );
			$settings_page->enqueue_assets();
		}
	}

	/**
	 * Handle import/export admin actions.
	 *
	 * Processes export and download example requests.
	 */
	public function handle_import_export_actions(): void {
		if ( ! isset( $_GET['wbc_action'] ) ) { // phpcs:ignore WordPress.Security.NonceVerification.Recommended
			return;
		}

		$action = sanitize_key( $_GET['wbc_action'] ); // phpcs:ignore WordPress.Security.NonceVerification.Recommended
		$import_export = new ImportExport( $this );

		if ( 'export' === $action ) {
			$import_export->handle_export();
		} elseif ( 'download_example' === $action ) {
			$import_export->download_example();
		}
	}

	/**
	 * Filter footer text on settings page.
	 *
	 * @param string|mixed $text Footer text.
	 *
	 * @return string|mixed
	 */
	public function admin_footer_text( $text ) {
		if ( ! $this->is_wbc_options_screen() ) {
			return $text;
		}

		return $text;
	}

	/**
	 * Show a plugin version in the update footer.
	 *
	 * @param string|mixed $content The content that will be printed.
	 *
	 * @return string|mixed
	 */
	public function update_footer( $content ) {
		if ( ! $this->is_wbc_options_screen() ) {
			return $content;
		}

		return sprintf(
		/* translators: %s: plugin version. */
			__( 'Version %s', 'woof-by-category-pro' ),
			WBC_PRO_VERSION
		);
	}

	/**
	 * Filter shortcode args to modify $args['taxonomies'] based on allowed filters.
	 * This is needed because HUSKY builds $args['taxonomies'] BEFORE our settings filter runs.
	 *
	 * @param array $args Shortcode args including 'taxonomies' and 'taxonomies_keys'.
	 *
	 * @return array Modified args.
	 */
	public function wbc_filter_shortcode_args( array $args ): array {
		$allowed_filters = $this->get_allowed_filters();

		if ( null === $allowed_filters ) {
			return $args;
		}

		// Filter taxonomies array - these are the actual term data passed to the view.
		if ( isset( $args['taxonomies'] ) && is_array( $args['taxonomies'] ) ) {
			foreach ( $args['taxonomies'] as $tax_key => $tax_data ) {
				if ( ! in_array( $tax_key, $allowed_filters, true ) ) {
					unset( $args['taxonomies'][ $tax_key ] );
				}
			}
		}

		// Filter taxonomies_keys - this controls what the view loops through.
		if ( isset( $args['taxonomies_keys'] ) && is_array( $args['taxonomies_keys'] ) ) {
			$args['taxonomies_keys'] = array_intersect( $args['taxonomies_keys'], $allowed_filters );
		}

		return $args;
	}
}