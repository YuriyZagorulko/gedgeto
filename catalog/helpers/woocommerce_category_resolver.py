import json
import sys


class WooCommerceCategoryResolver:
    """
    Single source of truth for existing WooCommerce categories.

    Loads woocommerce_categories.json eagerly and builds O(1) lookup index
    dictionaries keyed by category name, slug, and path. Stores the complete
    category object for each entry so that future API-based imports can
    access IDs, slugs, parent IDs, etc. without reloading the file.

    The primary resolution pipeline is:
        supplier_category_name
            → category_mapping.json lookup
            → WooCommerce category **name** (not path)
            → retrieve the category object's `path` field
            → validate that the path exists in the _by_path index
            → return the validated path

    The resolver provides `resolve_category_path()`, which is the single
    source of truth for category resolution used by both the validation
    phase and the CSV generation phase.

    Fails fast if:
      - the JSON file cannot be found or read;
      - the JSON content is malformed;
      - the JSON is not a list;
      - duplicate category names, slugs, or paths are detected.
    """

    def __init__(self, json_path):
        self._json_path = json_path
        self._by_name = None  # dict: {name: category_object}
        self._by_slug = None  # dict: {slug: category_object}
        self._by_path = None  # dict: {path: category_object}

        # Load eagerly — fail at startup, not halfway through the import.
        self._load()

    @staticmethod
    def _die(message):
        """Print an error message to stderr and exit."""
        print(message, file=sys.stderr)
        sys.exit(1)

    def _load(self):
        """Load and index woocommerce_categories.json (called once from __init__)."""
        # ── Step 1: Read file ────────────────────────────────────────────
        try:
            with open(self._json_path, "r", encoding="utf-8") as f:
                raw = f.read()
        except FileNotFoundError:
            self._die(
                f"ERROR: Unable to load WooCommerce category export:\n"
                f"{self._json_path}\n\n"
                f"Run export_woocommerce_categories.php first.\n"
                f"Import aborted."
            )
        except OSError as e:
            self._die(
                f"ERROR: Unable to read WooCommerce category export:\n"
                f"{self._json_path}\n"
                f"Reason: {e}\n\n"
                f"Import aborted."
            )

        # ── Step 2: Parse JSON ───────────────────────────────────────────
        try:
            categories = json.loads(raw)
        except json.JSONDecodeError as e:
            self._die(
                f"ERROR: Invalid JSON in WooCommerce category export:\n"
                f"{self._json_path}\n"
                f"Parse error: {e}\n\n"
                f"Run export_woocommerce_categories.php to regenerate the file.\n"
                f"Import aborted."
            )

        # ── Step 3: Must be a list ───────────────────────────────────────
        if not isinstance(categories, list):
            self._die(
                f"ERROR: WooCommerce category export must contain a JSON array.\n"
                f"{self._json_path}\n\n"
                f"Run export_woocommerce_categories.php to regenerate the file.\n"
                f"Import aborted."
            )

        # ── Step 4: Build indexes and detect duplicates ──────────────────
        by_name = {}
        by_slug = {}
        by_path = {}
        name_duplicates = []   # list of (name, [(path, idx), ...])
        slug_duplicates = []   # list of (slug, [(name, path, idx), ...])
        path_duplicates = []   # list of (path, [(name, idx), ...])

        for i, cat in enumerate(categories):
            if not isinstance(cat, dict):
                self._die(
                    f"ERROR: Invalid entry at index {i} in WooCommerce category export.\n"
                    f"Expected a JSON object, got {type(cat).__name__}.\n"
                    f"{self._json_path}\n\n"
                    f"Import aborted."
                )

            name = cat.get("name", "").strip()
            if not name:
                self._die(
                    f"ERROR: Empty or missing 'name' field at index {i} in:\n"
                    f"{self._json_path}\n\n"
                    f"Run export_woocommerce_categories.php to regenerate the file.\n"
                    f"Import aborted."
                )

            slug = cat.get("slug", "").strip()
            if not slug:
                self._die(
                    f"ERROR: Empty or missing 'slug' field at index {i} in:\n"
                    f"{self._json_path}\n\n"
                    f"Run export_woocommerce_categories.php to regenerate the file.\n"
                    f"Import aborted."
                )

            path = cat.get("path", name)
            if not isinstance(path, str) or not path.strip():
                self._die(
                    f"ERROR: Empty or missing 'path' field at index {i} in:\n"
                    f"{self._json_path}\n\n"
                    f"Run export_woocommerce_categories.php to regenerate the file.\n"
                    f"Import aborted."
                )

            # ── Check for duplicate name ─────────────────────────────
            if name in by_name:
                if not any(d[0] == name for d in name_duplicates):
                    first_cat = by_name[name]
                    first_path = first_cat.get("path", first_cat.get("name", ""))
                    name_duplicates.append((name, [(first_path, i)]))
                name_duplicates[-1][1].append((path, i))
            else:
                by_name[name] = cat

            # ── Check for duplicate slug ─────────────────────────────
            if slug in by_slug:
                if not any(d[0] == slug for d in slug_duplicates):
                    first_cat = by_slug[slug]
                    first_name = first_cat.get("name", "")
                    first_path = first_cat.get("path", first_name)
                    slug_duplicates.append((slug, [(first_name, first_path, i)]))
                slug_duplicates[-1][1].append((name, path, i))
            else:
                by_slug[slug] = cat

            # ── Check for duplicate path ─────────────────────────────
            if path in by_path:
                if not any(d[0] == path for d in path_duplicates):
                    first_cat = by_path[path]
                    first_name = first_cat.get("name", "")
                    path_duplicates.append((path, [(first_name, i)]))
                path_duplicates[-1][1].append((name, i))
            else:
                by_path[path] = cat

        # ── Report duplicate names ───────────────────────────────────────
        if name_duplicates:
            message_parts = [
                "ERROR: Duplicate category names detected in woocommerce_categories.json",
                "",
            ]
            for dup_name, occurrences in name_duplicates:
                message_parts.append(f'Duplicate name: "{dup_name}"')
                for j, (occ_path, occ_idx) in enumerate(occurrences):
                    message_parts.append(f"  Category #{j + 1}")
                    message_parts.append(f"  Path: {occ_path}")
                message_parts.append("")

            message_parts.append(
                "Category names must be unique for this importer."
            )
            message_parts.append("Import aborted.")
            self._die("\n".join(message_parts))

        # ── Report duplicate slugs ───────────────────────────────────────
        if slug_duplicates:
            message_parts = [
                "ERROR: Duplicate category slugs detected in woocommerce_categories.json",
                "",
            ]
            for dup_slug, occurrences in slug_duplicates:
                message_parts.append(f'Duplicate slug: "{dup_slug}"')
                for j, (occ_name, occ_path, occ_idx) in enumerate(occurrences):
                    message_parts.append(f"  Category #{j + 1}")
                    message_parts.append(f"  Name: {occ_name}")
                    message_parts.append(f"  Path: {occ_path}")
                message_parts.append("")

            message_parts.append(
                "Category slugs must be unique for this importer."
            )
            message_parts.append("Import aborted.")
            self._die("\n".join(message_parts))

        # ── Report duplicate paths ───────────────────────────────────────
        if path_duplicates:
            message_parts = [
                "ERROR: Duplicate category paths detected in woocommerce_categories.json",
                "",
            ]
            for dup_path, occurrences in path_duplicates:
                message_parts.append(f'Duplicate path: "{dup_path}"')
                for j, (occ_name, occ_idx) in enumerate(occurrences):
                    message_parts.append(f"  Category #{j + 1}")
                    message_parts.append(f"  Name: {occ_name}")
                message_parts.append("")

            message_parts.append(
                "Category paths must be unique for this importer."
            )
            message_parts.append("Import aborted.")
            self._die("\n".join(message_parts))

        self._by_name = by_name
        self._by_slug = by_slug
        self._by_path = by_path

    # ── Public lookup methods ───────────────────────────────────────────

    def resolve(self, category_name):
        """
        Verify that a category name exists in WooCommerce and return its
        official name.

        Args:
            category_name: The category name to look up.

        Returns:
            The official category name if found, or None if not found.
        """
        cat = self._by_name.get(category_name)
        return cat.get("name") if cat else None

    def resolve_by_slug(self, slug):
        """
        Verify that a category slug exists in WooCommerce and return its
        official category name.

        Args:
            slug: The category slug to look up.

        Returns:
            The official category name if found, or None if not found.
        """
        cat = self._by_slug.get(slug)
        return cat.get("name") if cat else None

    def get_category(self, category_name):
        """
        Return the complete WooCommerce category object by name.

        Args:
            category_name: The category name to look up.

        Returns:
            The full category dict if found, or None if not found.
        """
        return self._by_name.get(category_name)

    def get_category_by_slug(self, slug):
        """
        Return the complete WooCommerce category object by slug.

        Args:
            slug: The category slug to look up.

        Returns:
            The full category dict if found, or None if not found.
        """
        return self._by_slug.get(slug)

    def get_category_by_path(self, path):
        """
        Return the complete WooCommerce category object by path.

        The path is the primary lookup key used in CSV output. This method
        is the single source of truth for resolving a WooCommerce category
        path to its full category object.

        Args:
            path: The category path to look up.

        Returns:
            The full category dict if found, or None if not found.
        """
        return self._by_path.get(path)

    def resolve_category_path(self, supplier_category_name, category_map, sku=""):
        """
        Resolve a supplier category name to its WooCommerce category path.

        This is the single resolution pipeline used by both the validation
        phase and the CSV generation phase:

            supplier_category_name
                → category_mapping.json lookup
                → WooCommerce category **name** (e.g. "Наклейки")
                → retrieve the category object's `path` field
                  (e.g. "Інше > Наклейки")
                → validate that the path exists in the _by_path index
                → return the validated path

        The category_mapping.json maps supplier names to WooCommerce
        category **names**, not paths. The resolver looks up the mapped
        name in _by_name, extracts its `path`, verifies that the path
        is present in _by_path, and returns it.

        Args:
            supplier_category_name: The supplier category name to resolve.
            category_map: The category_mapping.json dict.
            sku: Product SKU or identifier (for error messages).

        Returns:
            The WooCommerce category path string.

        Raises:
            ValueError: If any step in the resolution pipeline fails,
                with a descriptive message indicating the exact reason.
        """
        name = str(supplier_category_name or "").strip()

        if not name:
            raise ValueError(
                f"Empty supplier category name (SKU: {sku})"
            )

        # Step 1: Look up in category_mapping.json
        if name not in category_map:
            raise ValueError(
                f"Supplier category '{name}' not found "
                f"in category_mapping.json (SKU: {sku})"
            )

        mapped_name = category_map[name]

        # Step 2: Look up the mapped WooCommerce category by name
        # The category_mapping maps supplier names to WooCommerce
        # category names (e.g. "Наклейки"), not paths (e.g. "Інше > Наклейки").
        cat = self._by_name.get(mapped_name)
        if cat is not None:
            path = cat.get("path")
            if isinstance(path, str) and path.strip():
                # Step 3: Verify the path exists in the _by_path index.
                # This ensures the path that will be written to the CSV
                # is actually a valid WooCommerce category path.
                if path in self._by_path:
                    return path
                raise ValueError(
                    f"Category '{mapped_name}' has path '{path}' "
                    f"which is not indexed in _by_path (SKU: {sku})"
                )
            raise ValueError(
                f"Category '{mapped_name}' has no valid 'path' "
                f"(SKU: {sku})"
            )

        raise ValueError(
            f"Mapped WooCommerce category '{mapped_name}' "
            f"not found in WooCommerce categories (SKU: {sku})"
        )

    @property
    def is_loaded(self):
        """Check whether the indexes have been loaded."""
        return self._by_name is not None