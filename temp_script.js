<script>
        // Get all deal cards
        const cards = Array.from(document.querySelectorAll('.deal-card'));

        // Track current filter state
        let currentStoreFilter = 'All';
        let quickFilter = 'all'; // 'all', 'free', 'under5', 'rated90'
        let currentWishlistFilter = 'all'; // 'all' or 'saved'

        // Quick filter handler function
        function setQuickFilter(filterType) {
            const quickFilterPills = document.querySelectorAll('.quick-filter-pill');

            // Update active pill state
            quickFilterPills.forEach(pill => {
                pill.classList.remove('active');
                if (pill.getAttribute('data-filter') === filterType) {
                    pill.classList.add('active');
                }
            });

            quickFilter = filterType;
            updateCards();
        }

        // Update and render filtered/sorted cards
        function updateCards() {
            const searchQuery = document.getElementById('searchInput').value.toLowerCase();
            const sortValue = document.getElementById('sortSelect').value;
            const storeFilterBtns = document.querySelectorAll('.store-filter-btn');

            // Get current store filter from active button
            currentStoreFilter = 'All';
            storeFilterBtns.forEach(btn => {
                if (btn.classList.contains('active')) {
                    currentStoreFilter = btn.getAttribute('data-store');
                }
            });

            const grid = document.getElementById('dealsGrid');

            // First, show all cards by resetting display styles
            cards.forEach(card => card.style.display = '');

            // Filter cards by search query AND store filter AND quick filter AND wishlist
            const filteredCards = cards.filter(card => {
                const title = card.getAttribute('data-title') || '';
                const store = card.getAttribute('data-store');

                // Basic filters: search and store
                const matchesSearch = title.toLowerCase().includes(searchQuery);
                const matchesStore = currentStoreFilter === 'All' || store === currentStoreFilter;

                // Quick filter logic (applied after basic filters)
                let matchesQuickFilter = true;
                if (quickFilter !== 'all') {
                    const salePriceUSD = parseFloat(card.dataset.usdSale.replace('$', '')) || 0;
                    const steamRatingPercent = parseInt(card.getAttribute('data-rating') || '0');

                    switch (quickFilter) {
                        case 'free':
                            matchesQuickFilter = salePriceUSD === 0;
                            break;
                        case 'under5':
                            matchesQuickFilter = salePriceUSD <= 5.00;
                            break;
                        case 'rated90':
                            matchesQuickFilter = steamRatingPercent >= 90;
                            break;
                    }
                }

                // Wishlist filter logic (applied last)
                let matchesWishlist = true;
                const cardDealId = parseInt(card.getAttribute('data-id'));
                if (savedGameIds.size > 0 && savedGameIds.has(cardDealId)) {
                    // If wishlist filter is set to 'saved', only show saved items
                    if (currentWishlistFilter === 'saved') {
                        matchesWishlist = true;
                    } else {
                        matchesWishlist = false;
                    }
                }

                return matchesSearch && matchesStore && matchesQuickFilter && matchesWishlist;
            });

            // Clear grid to ensure DOM order updates correctly
            grid.innerHTML = '';

            // Sort filtered cards based on sort value
            if (sortValue === 'Popular') {
                filteredCards.sort((a, b) => {
                    const av = parseFloat(a.getAttribute('data-reviews'));
                    const bv = parseFloat(b.getAttribute('data-reviews'));
                    return (isNaN(av) ? 0 : av) - (isNaN(bv) ? 0 : bv);
                });
            } else if (sortValue === 'Biggest Discount') {
                filteredCards.sort((a, b) => {
                    const av = parseFloat(a.getAttribute('data-savings'));
                    const bv = parseFloat(b.getAttribute('data-savings'));
                    return (isNaN(bv) ? 0 : bv) - (isNaN(av) ? 0 : av);
                });
            } else if (sortValue === 'Lowest Price') {
                // data-price has $ prefix, strip it safely and check for NaN (0 is valid!)
                filteredCards.sort((a, b) => {
                    const aVal = parseFloat(a.getAttribute('data-price').replace('$', ''));
                    const bVal = parseFloat(b.getAttribute('data-price').replace('$', ''));
                    return (isNaN(aVal) ? 999 : aVal) - (isNaN(bVal) ? 999 : bVal);
                });
            }

            // Append sorted, filtered cards to grid (only matching ones will be in filteredCards)
            filteredCards.forEach(card => grid.appendChild(card));
        }

        // Handle store filter button clicks
        function filterByStore(storeName) {
            const storeFilterBtns = document.querySelectorAll('.store-filter-btn');

            // Update active button state
            storeFilterBtns.forEach(btn => {
                btn.classList.remove('active');
                if (btn.getAttribute('data-store') === storeName) {
                    btn.classList.add('active');
                }
            });

            // Update current filter and re-render
            updateCards();
        }

        // Initial render on page load
        updateCards();

        // Apply sorting when dropdown changes
        document.getElementById('sortSelect').addEventListener('change', updateCards);

        // Add input listener for immediate filtering as user types
        document.getElementById('searchInput').addEventListener('input', updateCards);

        // Currency switcher elements
        const currencySwitch = document.getElementById('currencySwitch');
        let selectedCurrency = 'USD';

        // Initialize currency from localStorage
        const savedCurrency = localStorage.getItem('selectedCurrency') || 'USD';
        if (savedCurrency) {
            selectedCurrency = savedCurrency;
            updateAllPrices(savedCurrency);
        }

        function handleAction(url, actionText) {
            window.open(url, '_blank');
        }

        // Currency switch functionality
        currencySwitch.addEventListener('change', (e) => {
            selectedCurrency = e.target.value;
            localStorage.setItem('selectedCurrency', selectedCurrency);
            updateAllPrices(selectedCurrency);
        });

        function updateAllPrices(currency) {
            cards.forEach(card => {
                // Get the sale price USD value from data attribute
                const usdSaleMatch = card.dataset.usdSale.match(/\$?([\d.,]+)/);
                const usdOrigMatch = card.dataset.usdOrig.match(/\$?([\d.,]+)/);

                if (usdSaleMatch) {
                    let usdPrice = parseFloat(usdSaleMatch[1].replace(',', ''));
                    const eurRate = 0.92;
                    const hufRate = 385; // Updated HUF rate for more accuracy

                    // Update sale price element
                    if (currency === 'USD') {
                        card.querySelector('.sale-price').textContent = "\$" + Math.round(usdPrice * 100) / 100;
                    } else if (currency === 'EUR') {
                        const eurPrice = Math.round((usdPrice * eurRate) * 100) / 100;
                        card.querySelector('.sale-price').textContent = "€" + eurPrice;
                    } else if (currency === 'HUF') {
                        const hufPrice = Math.round(usdPrice * hufRate);
                        card.querySelector('.sale-price').textContent = hufPrice.toLocaleString('en-US') + " Ft";
                    }

                    // Update original price element if it exists and has USD value
                    const originalPriceEl = card.querySelector('.original-price');
                    if (originalPriceEl && usdOrigMatch) {
                        let usdOrigPrice = parseFloat(usdOrigMatch[1].replace(',', ''));
                        if (currency === 'USD') {
                            originalPriceEl.textContent = "\$" + Math.round(usdOrigPrice * 100) / 100;
                        } else if (currency === 'EUR') {
                            const eurOrigPrice = Math.round((usdOrigPrice * eurRate) * 100) / 100;
                            originalPriceEl.textContent = "€" + eurOrigPrice;
                        } else if (currency === 'HUF') {
                            const hufOrigPrice = Math.round(usdOrigPrice * hufRate);
                            originalPriceEl.textContent = hufOrigPrice.toLocaleString('en-US') + " Ft";
                        }
                    }
                }
            });
        }

        // Wishlist functionality
        let savedGameIds = new Set(JSON.parse(localStorage.getItem('saved_game_deals') || '[]'));

        // Function to toggle favorite status
        function toggleFavorite(event) {
            event.preventDefault();
            event.stopPropagation();
            const heartBtn = event.currentTarget;
            const dealId = parseInt(heartBtn.getAttribute('data-id'));

            if (savedGameIds.has(dealId)) {
                // Remove from favorites
                savedGameIds.delete(dealId);
                heartBtn.classList.remove('favorited');
                heartBtn.querySelector('.heart-icon').setAttribute('fill', 'none');
                heartBtn.querySelector('.heart-icon').setAttribute('stroke', '#667eea');
            } else {
                // Add to favorites
                savedGameIds.add(dealId);
                heartBtn.classList.add('favorited');
                heartBtn.querySelector('.heart-icon').setAttribute('fill', '#ff4757');
                heartBtn.querySelector('.heart-icon').setAttribute('stroke', '#ff4757');
            }

            localStorage.setItem('saved_game_deals', JSON.stringify(Array.from(savedGameIds)));
            updateWishlistCount();
        }

        // Function to update wishlist count
        function updateWishlistCount() {
            const wishlistFilterBtns = document.querySelectorAll('.wishlist-filter-btn');
            const savedCountEl = document.querySelector('.wishlist-count');

            if (savedCountEl) {
                savedCountEl.textContent = savedGameIds.size.toLocaleString();
            }

            // Highlight cards that are saved (already handled by event delegation on #dealsGrid)
            const allCards = Array.from(document.querySelectorAll('.deal-card'));
            allCards.forEach(card => {
                const cardDealId = parseInt(card.getAttribute('data-id'));
                const heartBtn = card.querySelector('.heart-toggle');
                if (heartBtn && savedGameIds.has(cardDealId)) {
                    heartBtn.classList.add('favorited');
                    heartBtn.style.boxShadow = '0 0 8px rgba(255, 71, 87, 0.6)';
                } else {
                    heartBtn.classList.remove('favorited');
                    heartBtn.style.boxShadow = 'none';
                }
            });
        }

        // Function to handle wishlist filter clicks
        function handleWishlistFilter(event) {
            event.preventDefault();
            event.stopPropagation();
            const wishlistFilterBtns = document.querySelectorAll('.wishlist-filter-btn');

            wishlistFilterBtns.forEach(btn => btn.classList.remove('active'));
            const clickedBtn = event.currentTarget;
            clickedBtn.classList.add('active');

            // Update current wishlist filter state from the clicked button's data attribute
            currentWishlistFilter = clickedBtn.getAttribute('data-filter-wishlist');

            updateCards();
        }

        // Event delegation on #dealsGrid for wishlist filter buttons and heart toggles
        const dealsGrid = document.getElementById('dealsGrid');
        if (dealsGrid) {
            dealsGrid.addEventListener('click', (e) => {
                const wishBtn = e.target.closest('.wishlist-filter-btn');
                const heartBtn = e.target.closest('.heart-toggle');

                if (wishBtn) {
                    handleWishlistFilter(e);
                } else if (heartBtn) {
                    toggleFavorite(e);
                }
            });
        }

        // Initialize wishlist state on page load
        updateWishlistCount();
    </script>