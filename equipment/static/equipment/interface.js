const filterOptions = document.querySelector(".filter-options");
if (filterOptions) {
  const compact = window.matchMedia("(max-width: 62rem)");
  const syncFilters = () => {
    filterOptions.open = !compact.matches || filterOptions.hasAttribute("data-errors");
  };
  syncFilters();
  compact.addEventListener("change", syncFilters);
}

document.querySelector(".form-feedback")?.focus();
