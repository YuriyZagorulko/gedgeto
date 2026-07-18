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
	 * Categories per page.
	 */
	private const PER_PAGE = 50;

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
		$woof_filters = $this->get_woof_filters();
		$settings     = $this->get_settings();

		// Get current page and search query.
		$current_page = $this->get_current_page();
		$search_query = $this->get_search_query();

		// Get categories with pagination and search.
		$categories = $this->get_paginated_categories( $current_page, self::PER_PAGE, $search_query );
		$total       = $this->get_total_categories( $search_query );

		?>

		<form id="wbc-options" method="POST" action="options.php">
			<?php
			settings_fields( 'wbc_pro_group' );
			do_settings_sections( 'wbc-pro' );
			// Preserve pagination and search.
			$this->render_pagination_fields( $current_page, $search_query );
			?>

			<?php $this->render_global_filters_section( $woof_filters ); ?>

			<hr class="wbc-section-separator">

			<div class="wbc-category-section">
				<h3><?php echo esc_html( __( 'Category-specific Filters', 'woof-by-category-pro' ) ); ?></h3>
				<p class="description">
					<?php echo esc_html( __( 'These filters are displayed only for the selected product category.', 'woof-by-category-pro' ) ); ?>
				</p>

				<?php $this->render_search_form(); ?>

				<?php $this->render_summary( $total, $current_page, self::PER_PAGE ); ?>

				<table class="form-table" id="wbc-settings-table">
					<thead>
						<tr>
							<th scope="col"><?php echo esc_html( __( 'Product Category', 'woof-by-category-pro' ) ); ?></th>
							<th scope="col"><?php echo esc_html( __( 'Allowed Filters', 'woof-by-category-pro' ) ); ?></th>
						</tr>
					</thead>
					<tbody>
						<?php $this->render_category_rows( $categories, $woof_filters, $settings, $current_page ); ?>
					</tbody>
				</table>

				<?php
				$this->render_pagination_controls( $total, $current_page, self::PER_PAGE, $search_query );
				submit_button( __( 'Save Settings', 'woof-by-category-pro' ) );
				?>
			</div>
		</form>
		<?php
	}

	/**
	 * Render the Global Filters section.
	 *
	 * @param array $woof_filters WOOF filters [tax => label].
	 */
	private function render_global_filters_section( array $woof_filters ): void {
		$global_filters = $this->main->get_global_filters();
		?>
		<div class="wbc-ie-card wbc-global-filters-section">
			<h3><?php echo esc_html( __( 'Global Filters', 'woof-by-category-pro' ) ); ?></h3>
			<p class="description">
				<?php echo esc_html( __( 'These filters are displayed on every WooCommerce product category page.', 'woof-by-category-pro' ) ); ?>
			</p>
			<select id="wbc-global-filters" class="wbc-tom-select" name="woof_by_category_global_filters[]" multiple>
				<?php foreach ( $woof_filters as $tax => $label ) : ?>
					<option value="<?php echo esc_attr( $tax ); ?>" <?php selected( in_array( $tax, $global_filters, true ), true ); ?>>
						<?php echo esc_html( $label ); ?>
					</option>
				<?php endforeach; ?>
			</select>
		</div>
		<?php
	}

	/**
	 * Render search form.
	 */
	private function render_search_form(): void {
		$search_query = $this->get_search_query();
		$current_page = $this->get_current_page();
		?>
		<form method="GET" action="">
			<input type="hidden" name="page" value="wbc-pro">
			<input type="hidden" name="tab" value="settings">
			<?php if ( $current_page > 1 ) : ?>
				<input type="hidden" name="paged" value="<?php echo esc_attr( $current_page ); ?>">
			<?php endif; ?>
			<p class="search-box">
				<label class="screen-reader-text" for="wbc-search-input"><?php echo esc_html( __( 'Search Categories', 'woof-by-category-pro' ) ); ?></label>
				<input type="search" id="wbc-search-input" name="s" value="<?php echo esc_attr( $search_query ); ?>">
				<?php submit_button( __( 'Search Categories', 'woof-by-category-pro' ), '', '', false ); ?>
				<?php if ( $search_query ) : ?>
					<a class="button" href="<?php echo esc_url( remove_query_arg( [ 's', 'paged' ] ) ); ?>">
						<?php echo esc_html( __( 'Clear', 'woof-by-category-pro' ) ); ?>
					</a>
				<?php endif; ?>
			</p>
		</form>
		<?php
	}

	/**
	 * Render summary text.
	 *
	 * @param int $total Total categories.
	 * @param int $current_page Current page.
	 * @param int $per_page Per page.
	 */
	private function render_summary( int $total, int $current_page, int $per_page ): void {
		if ( 0 === $total ) {
			echo '<p class="description">' . esc_html( __( 'No categories found.', 'woof-by-category-pro' ) ) . '</p>';
			return;
		}

		$start = ( $current_page - 1 ) * $per_page + 1;
		$end   = min( $current_page * $per_page, $total );

		/* translators: 1: start number, 2: end number, 3: total */
		$text = sprintf( __( 'Showing %1$d–%2$d of %3$d categories.', 'woof-by-category-pro' ), $start, $end, $total );

		echo '<p class="description">' . esc_html( $text ) . '</p>';
	}

	/**
	 * Render hidden pagination fields to preserve state on save.
	 *
	 * @param int    $current_page Current page.
	 * @param string $search_query Search query.
	 */
	private function render_pagination_fields( int $current_page, string $search_query ): void {
		if ( $current_page > 1 ) {
			printf( '<input type="hidden" name="paged" value="%d">', esc_attr( $current_page ) );
		}

		if ( $search_query ) {
			printf( '<input type="hidden" name="s" value="%s">', esc_attr( $search_query ) );
		}
	}

	/**
	 * Render pagination controls.
	 *
	 * @param int    $total Total categories.
	 * @param int    $current_page Current page.
	 * @param int    $per_page Per page.
	 * @param string $search_query Search query.
	 */
	private function render_pagination_controls( int $total, int $current_page, int $per_page, string $search_query ): void {
		if ( $total <= $per_page ) {
			return;
		}

		$base_url = add_query_arg(
			array_filter(
				[
					'page' => 'wbc-pro',
					'paged' => false,
					's' => $search_query ?: false,
				]
			),
			admin_url( 'options-general.php' )
		);

		$total_pages = (int) ceil( $total / $per_page );

		echo '<br class="clear">';
		echo '<div class="tablenav">';
		echo '<div class="tablenav-pages">';
		echo '<span class="displaying-num">' . esc_html( sprintf( _n( '%s item', '%s items', $total, 'woof-by-category-pro' ), number_format_i18n( $total ) ) ) . '</span>';
		echo '<span class="pagination-links">';

		// First page button.
		if ( $current_page > 1 ) {
			printf(
				'<span class="tablenav-pages-navspan"><a class="first-page button" href="%s"><span class="screen-reader-text">%s</span><span aria-hidden="true">%s</span></a></span>',
				esc_url( add_query_arg( 'paged', 1, $base_url ) ),
				esc_html__( 'First page', 'woof-by-category-pro' ),
				'&laquo;'
			);
		} else {
			printf(
				'<span class="tablenav-pages-navspan"><span class="first-page button disabled" aria-hidden="true">%s</span></span>',
				'&laquo;'
			);
		}

		// Previous page button.
		if ( $current_page > 1 ) {
			printf(
				'<span class="tablenav-pages-navspan"><a class="prev-page button" href="%s"><span class="screen-reader-text">%s</span><span aria-hidden="true">%s</span></a></span>',
				esc_url( add_query_arg( 'paged', $current_page - 1, $base_url ) ),
				esc_html__( 'Previous page', 'woof-by-category-pro' ),
				'&lsaquo;'
			);
		} else {
			printf(
				'<span class="tablenav-pages-navspan"><span class="prev-page button disabled" aria-hidden="true">%s</span></span>',
				'&lsaquo;'
			);
		}

		// Current page indicator.
		echo '<span class="paging-input">';
		echo '<span class="current-page">' . esc_html( number_format_i18n( $current_page ) ) . '</span>';
		echo '<span class="tablenav-paging-text"> ' . esc_html__( 'of', 'woof-by-category-pro' ) . ' <span class="total-pages">' . esc_html( number_format_i18n( $total_pages ) ) . '</span></span>';
		echo '</span>';

		// Next page button.
		if ( $current_page < $total_pages ) {
			printf(
				'<span class="tablenav-pages-navspan"><a class="next-page button" href="%s"><span class="screen-reader-text">%s</span><span aria-hidden="true">%s</span></a></span>',
				esc_url( add_query_arg( 'paged', $current_page + 1, $base_url ) ),
				esc_html__( 'Next page', 'woof-by-category-pro' ),
				'&rsaquo;'
			);
		} else {
			printf(
				'<span class="tablenav-pages-navspan"><span class="next-page button disabled" aria-hidden="true">%s</span></span>',
				'&rsaquo;'
			);
		}

		// Last page button.
		if ( $current_page < $total_pages ) {
			printf(
				'<span class="tablenav-pages-navspan"><a class="last-page button" href="%s"><span class="screen-reader-text">%s</span><span aria-hidden="true">%s</span></a></span>',
				esc_url( add_query_arg( 'paged', $total_pages, $base_url ) ),
				esc_html__( 'Last page', 'woof-by-category-pro' ),
				'&raquo;'
			);
		} else {
			printf(
				'<span class="tablenav-pages-navspan"><span class="last-page button disabled" aria-hidden="true">%s</span></span>',
				'&raquo;'
			);
		}

		echo '</span>';
		echo '</div>';
		echo '</div>';
	}

	/**
	 * Render category rows recursively.
	 *
	 * @param WP_Term[] $categories   Categories.
	 * @param array     $woof_filters  WOOF filters [tax => label].
	 * @param array     $settings      Current settings.
	 * @param int       $base_index     Base index for the first category row.
	 */
	private function render_category_rows( array $categories, array $woof_filters, array $settings, int $base_index ): void {
		?>
		<tr class="wbc-shop-row">
			<td>
				<strong><?php echo esc_html( __( 'Shop Page', 'woof-by-category-pro' ) ); ?></strong>
				<p class="description" style="margin:4px 0 0;font-size:12px;">
					<?php echo esc_html( __( 'These filters are displayed on the Shop page before a category is selected.', 'woof-by-category-pro' ) ); ?>
				</p>
				<input type="hidden" name="woof_by_category_settings[0][category]" value="/">
			</td>
			<td>
				<?php $this->render_tom_select( 0, $woof_filters, $settings, '/' ); ?>
			</td>
		</tr>
		<?php

		if ( ! empty( $categories ) ) {
			$start_index = $base_index + 1;
			$this->render_category_tree( $categories, $woof_filters, $settings, 0, $start_index );
		}
	}

	/**
	 * Render category tree.
	 *
	 * @param WP_Term[] $categories   Categories.
	 * @param array     $woof_filters  WOOF filters.
	 * @param array     $settings      Current settings.
	 * @param int       $depth         Current depth.
	 * @param int       $row_index     Row index.
	 */
	private function render_category_tree( array $categories, array $woof_filters, array $settings, int $depth, int $row_index ): int {
		foreach ( $categories as $category ) {
			if ( ! $category instanceof WP_Term ) {
				continue;
			}

			$indent = str_repeat( '&nbsp;&nbsp;&nbsp;&nbsp;', $depth );
			?>
			<tr class="wbc-category-row">
				<td>
					<?php echo $indent; ?>
					<strong><?php echo esc_html( $category->name ); ?></strong>
					<input type="hidden" name="woof_by_category_settings[<?php echo esc_attr( $row_index ); ?>][category]" value="<?php echo esc_attr( $category->slug ); ?>">
				</td>
				<td>
					<?php $this->render_tom_select( $row_index, $woof_filters, $settings, $category->slug ); ?>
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
				$row_index = $this->render_category_tree( $children, $woof_filters, $settings, $depth + 1, $row_index + 1 );
			} else {
				++$row_index;
			}
		}

		return $row_index;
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
	 * Get current page.
	 *
	 * @return int Current page.
	 */
	private function get_current_page(): int {
		return max( 1, (int) filter_input( INPUT_GET, 'paged', FILTER_VALIDATE_INT ) );
	}

	/**
	 * Get search query.
	 *
	 * @return string Search query.
	 */
	private function get_search_query(): string {
		$query = filter_input( INPUT_GET, 's', FILTER_UNSAFE_RAW );

		return $query ? sanitize_text_field( wp_unslash( $query ) ) : '';
	}

	/**
	 * Get paginated categories.
	 *
	 * @param int    $current_page Current page.
	 * @param int    $per_page     Per page.
	 * @param string $search_query Search query.
	 *
	 * @return WP_Term[] Categories.
	 */
	private function get_paginated_categories( int $current_page, int $per_page, string $search_query ): array {
		$args = [
			'taxonomy'     => 'product_cat',
			'hide_empty'   => false,
			'orderby'      => 'name',
			'hierarchical' => false,
			'number'       => $per_page,
			'offset'       => ( $current_page - 1 ) * $per_page,
		];

		if ( $search_query ) {
			$args['name__like'] = $search_query;
		}

		$categories = get_terms( $args );

		if ( is_wp_error( $categories ) ) {
			return [];
		}

		return $categories;
	}

	/**
	 * Get total categories count.
	 *
	 * @param string $search_query Search query.
	 *
	 * @return int Total count.
	 */
	private function get_total_categories( string $search_query = '' ): int {
		$args = [
			'taxonomy'     => 'product_cat',
			'hide_empty'   => false,
			'hierarchical' => false,
			'fields'       => 'count',
		];

		if ( $search_query ) {
			$args['name__like'] = $search_query;
		}

		$categories = get_terms( $args );

		if ( is_wp_error( $categories ) ) {
			return 0;
		}

		return (int) $categories;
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

		// Tom Select CSS (bundled).
		wp_enqueue_style(
			'tom-select',
			constant( 'WBC_PRO_URL' ) . '/assets/vendor/tom-select/tom-select.default.min.css',
			[],
			constant( 'WBC_PRO_VERSION' )
		);

		// Tom Select JS (bundled).
		wp_enqueue_script(
			'tom-select',
			constant( 'WBC_PRO_URL' ) . '/assets/vendor/tom-select/tom-select.complete.min.js',
			[ 'jquery' ],
			constant( 'WBC_PRO_VERSION' ),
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
				searchField: 'text',
				search: true,
				hideSelected: true,
				maxItems: null,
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

/* Ensure native WordPress admin pagination alignment outside WP_List_Table context. */
#wbc-options .tablenav-pages {
	display: flex;
	align-items: center;
	flex-wrap: wrap;
	gap: 4px;
}
#wbc-options .tablenav-pages .displaying-num {
	margin-right: 4px;
	line-height: 28px;
}
#wbc-options .tablenav-pages .pagination-links {
	display: inline-flex;
	align-items: center;
	gap: 4px;
}
#wbc-options .tablenav-pages .tablenav-pages-navspan {
	display: inline-flex;
	align-items: center;
	line-height: 1;
}
#wbc-options .tablenav-pages .paging-input {
	display: inline-flex;
	align-items: center;
	line-height: 28px;
	margin: 0 4px;
}
#wbc-options .tablenav-pages .button {
	line-height: 28px;
	height: 28px;
	padding: 0 8px;
	min-width: 28px;
	text-align: center;
}
#wbc-options .tablenav-pages .button.disabled {
	opacity: 0.5;
	cursor: default;
}
#wbc-options .paging-input .current-page {
	min-height: auto;
}
CSS;
	}
}