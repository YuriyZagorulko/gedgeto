<?php
/**
 * Settings page class.
 *
 * @package woof-by-category-pro
 */

namespace YourVendor\WoofByCategoryPro;

use WP_Term;

/**
 * Settings page renderer.
 */
class SettingsPage {
	/**
	 * Plugin main instance.
	 *
	 * @var Main
	 */
	private $main;

	/**
	 * Constructor.
	 *
	 * @param Main $main Plugin main instance.
	 */
	public function __construct( Main $main ) {
		$this->main = $main;
	}

	/**
	 * Render the settings page.
	 */
	public function render(): void {
		$categories   = $this->get_all_product_categories();
		$woof_filters = $this->get_woof_filters();
		$settings     = $this->get_settings();
		?>
		<div class="wrap">
			<h2><?php echo esc_html( __( 'WOOF by Category Pro Settings', 'woof-by-category-pro' ) ); ?></h2>

			<form id="wbc-options" method="POST" action="options.php">
				<?php
				settings_fields( 'wbc_pro_group' );
				do_settings_sections( 'wbc-pro' );
				?>

				<table class="form-table" id="wbc-settings-table">
					<thead>
						<tr>
							<th scope="col"><?php echo esc_html( __( 'Product Category', 'woof-by-category-pro' ) ); ?></th>
							<th scope="col"><?php echo esc_html( __( 'Allowed Filters', 'woof-by-category-pro' ) ); ?></th>
						</tr>
					</thead>
					<tbody>
						<?php $this->render_category_rows( $categories, $woof_filters, $settings ); ?>
					</tbody>
				</table>

				<?php submit_button( __( 'Save Settings', 'woof-by-category-pro' ) ); ?>
			</form>
		</div>
		<?php
	}

	/**
	 * Render category rows recursively.
	 *
	 * @param WP_Term[] $categories   Categories.
	 * @param array     $woof_filters  WOOF filters [tax => label].
	 * @param array     $settings      Current settings.
	 */
	private function render_category_rows( array $categories, array $woof_filters, array $settings ): void {
		?>
		<tr class="wbc-shop-row">
			<td>
				<strong><?php echo esc_html( __( 'Shop Page', 'woof-by-category-pro' ) ); ?></strong>
				<input type="hidden" name="woof_by_category_settings[0][category]" value="/">
			</td>
			<td>
				<?php $this->render_tom_select( 0, $woof_filters, $settings, '/' ); ?>
			</td>
		</tr>
		<tr class="wbc-default-row">
			<td>
				<strong><?php echo esc_html( __( 'Default', 'woof-by-category-pro' ) ); ?></strong>
				<input type="hidden" name="woof_by_category_settings[1][category]" value="*">
			</td>
			<td>
				<?php $this->render_tom_select( 1, $woof_filters, $settings, '*' ); ?>
			</td>
		</tr>
		<?php

		if ( ! empty( $categories ) ) {
			$this->render_category_tree( $categories, $woof_filters, $settings, 0, 2 );
		}
	}

	/**
	 * Render category tree.
	 *
	 * @param WP_Term[] $categories   Categories.
	 * @param array     $woof_filters  WOOF filters.
	 * @param array     $settings      Current settings.
	 * @param int       $depth         Current depth.
	 * @param int       $row_index     Row index counter.
	 */
	private function render_category_tree( array $categories, array $woof_filters, array $settings, int $depth, int $row_index ): void {
		foreach ( $categories as $category ) {
			if ( ! $category instanceof WP_Term ) {
				continue;
			}

			$indent = str_repeat( '&nbsp;&nbsp;&nbsp;&nbsp;', $depth );
			$current_index = $row_index + 1;
			?>
			<tr class="wbc-category-row">
				<td>
					<?php echo $indent; ?>
					<strong><?php echo esc_html( $category->name ); ?></strong>
					<input type="hidden" name="woof_by_category_settings[<?php echo esc_attr( $current_index ); ?>][category]" value="<?php echo esc_attr( $category->slug ); ?>">
				</td>
				<td>
					<?php $this->render_tom_select( $current_index, $woof_filters, $settings, $category->slug ); ?>
				</td>
			</tr>
			<?php
			$children = get_terms(
				[
					'taxonomy'     => 'product_cat',
					'parent'       => $category->term_id,
					'hide_empty'   => false,
					'orderby'      => 'name',
					'hierarchical' => false,
				]
			);

			if ( ! is_wp_error( $children ) && ! empty( $children ) ) {
				$this->render_category_tree( $children, $woof_filters, $settings, $depth + 1, $current_index );
			}

			$row_index = $current_index;
		}
	}

	/**
	 * Render a Tom Select input.
	 *
	 * @param int   $row_index    Row index.
	 * @param array $woof_filters WOOF filters.
	 * @param array $settings     Current settings.
	 * @param string $slug        Category slug.
	 */
	private function render_tom_select( int $row_index, array $woof_filters, array $settings, string $slug ): void {
		$selected = $this->get_selected_filters( $slug, $settings );
		$select_id = 'wbc-filters-' . esc_attr( $slug );

		?>
		<select id="<?php echo esc_attr( $select_id ); ?>" class="wbc-tom-select" name="woof_by_category_settings[<?php echo esc_attr( $row_index ); ?>][filters][]" multiple>
			<?php foreach ( $woof_filters as $tax => $label ) : ?>
				<option value="<?php echo esc_attr( $tax ); ?>" <?php selected( in_array( $tax, $selected, true ), true ); ?>>
					<?php echo esc_html( $label ); ?>
				</option>
			<?php endforeach; ?>
		</select>
		<?php
	}

	/**
	 * Get selected filters for a category.
	 *
	 * @param string $slug    Category slug.
	 * @param array  $settings Current settings.
	 *
	 * @return array Selected filters.
	 */
	private function get_selected_filters( string $slug, array $settings ): array {
		foreach ( $settings as $group ) {
			if ( isset( $group['category'] ) && $group['category'] === $slug ) {
				return isset( $group['filters'] ) && is_array( $group['filters'] ) ? $group['filters'] : [];
			}
		}

		return [];
	}

	/**
	 * Get all product categories in a flat hierarchical list.
	 *
	 * @return WP_Term[]
	 */
	private function get_all_product_categories(): array {
		$categories = get_terms(
			[
				'taxonomy'     => 'product_cat',
				'hide_empty'   => false,
				'orderby'      => 'name',
				'hierarchical' => false,
			]
		);

		if ( is_wp_error( $categories ) ) {
			return [];
		}

		return $categories;
	}

	/**
	 * Get WOOF filters with labels.
	 *
	 * @return array [tax => label]
	 */
	private function get_woof_filters(): array {
		return $this->main->get_woof_filters();
	}

	/**
	 * Get current settings.
	 *
	 * @return array Settings.
	 */
	private function get_settings(): array {
		return (array) get_option( Main::OPTION_NAME, [] );
	}

	/**
	 * Enqueue Tom Select assets on the settings page.
	 */
	public function enqueue_assets(): void {
		wp_enqueue_style( 'wbc-pro-admin' );

		// Tom Select CSS from CDN.
		wp_enqueue_style(
			'tom-select',
			'https://cdn.jsdelivr.net/npm/tom-select@2.4.3/dist/css/tom-select.default.min.css',
			[],
			'2.4.3'
		);

		// Tom Select JS from CDN.
		wp_enqueue_script(
			'tom-select',
			'https://cdn.jsdelivr.net/npm/tom-select@2.4.3/dist/js/tom-select.complete.min.js',
			[ 'jquery' ],
			'2.4.3',
			true
		);

		wp_add_inline_style( 'wbc-pro-admin', $this->get_tom_select_css() );
		wp_add_inline_script( 'tom-select', $this->get_tom_select_js(), 'after' );
	}

	/**
	 * Get inline JS for Tom Select initialization.
	 *
	 * @return string JavaScript.
	 */
	private function get_tom_select_js(): string {
		return <<<JS
jQuery(document).ready(function($) {
	if (typeof TomSelect !== 'undefined') {
		$('.wbc-tom-select').each(function() {
			new TomSelect(this, {
				plugins: ['remove_button'],
				render: {
					option: function(data, escape) {
						return '<div>' + escape(data.text) + '</div>';
					},
					item: function(data, escape) {
						return '<div>' + escape(data.text) + '</div>';
					}
				}
			});
		});
	}
});
JS;
	}

	/**
	 * Get inline CSS for Tom Select.
	 *
	 * @return string CSS.
	 */
	private function get_tom_select_css(): string {
		return <<<CSS
.wbc-tom-select {
	width: 100%;
	min-height: 36px;
}
.wbc-settings-table td {
	vertical-align: middle;
}
.wbc-settings-table .wbc-category-row td:first-child {
	min-width: 200px;
}
.wbc-settings-table .wbc-shop-row td:first-child,
.wbc-settings-table .wbc-default-row td:first-child {
	min-width: 150px;
}
.wbc-settings-table .tomselected {
	max-width: 100%;
}
CSS;
	}
}