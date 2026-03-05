document.addEventListener('DOMContentLoaded', function () {
    // --- Element References ---
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const analysisForm = document.getElementById('analysis-form');
    const fileUploadArea = document.getElementById('file-upload-area');
    const fileUpload = document.getElementById('file-upload');
    const fileNameDisplay = document.getElementById('file-name-display');
    const columnDisplayArea = document.getElementById('column-display-area'); // Area baru

    const resultsSection = document.getElementById('results-section');
    const resultsContainer = document.getElementById('results-container');
    const submitButton = document.getElementById('submit-analysis');
    const submitSpinner = document.getElementById('submit-spinner');

    // --- Event Listeners ---
    fileUploadArea.addEventListener('click', () => fileUpload.click());
    fileUpload.addEventListener('change', handleFileSelect);
    analysisForm.addEventListener('submit', handleAnalysisRequest);

    // --- Functions ---

    /**
     * Handles file selection, updates UI, and triggers column fetching.
     */
    async function handleFileSelect() {
        if (fileUpload.files.length === 0) {
            columnDisplayArea.innerHTML = ''; // Kosongkan jika tidak ada file
            fileNameDisplay.textContent = '';
            return;
        }
        
        const file = fileUpload.files[0];
        fileNameDisplay.textContent = `File terpilih: ${file.name}`;
        
        // Ambil dan tampilkan kolom
        await fetchAndDisplayColumns(file);
    }

    /**
     * Fetches column names from the backend and displays them.
     * @param {File} file The user-selected file.
     */
    async function fetchAndDisplayColumns(file) {
        columnDisplayArea.innerHTML = '<p class="text-muted">Membaca kolom...</p>';

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('/api/get_columns', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: formData
            });

            const result = await response.json();

            if (!response.ok || result.error) {
                throw new Error(result.error || 'Gagal memuat kolom dari file.');
            }

            displayColumns(result.columns);

        } catch (error) {
            columnDisplayArea.innerHTML = `<div class="alert alert-danger alert-sm">Error: ${error.message}</div>`;
        }
    }

    /**
     * Displays the detected columns in the UI.
     * @param {string[]} columns Array of column names.
     */
    function displayColumns(columns) {
        if (!columns || columns.length === 0) {
            columnDisplayArea.innerHTML = '<p class="text-warning">Tidak ada kolom yang terdeteksi.</p>';
            return;
        }

        const header = '<h6>Kolom yang Terdeteksi:</h6>';
        const badges = columns.map(col => `<span class="badge bg-secondary me-1 mb-1">${col}</span>`).join('');
        
        // Kolom pertama akan diabaikan dalam analisis
        const note = `<p class="form-text mt-2">Catatan: Kolom <strong>${columns[0]}</strong> akan dianggap sebagai ID dan diabaikan dalam perhitungan clustering.</p>`;

        columnDisplayArea.innerHTML = header + badges + note;
    }

    /**
     * Handles the main analysis form submission.
     * @param {Event} e The form submission event.
     */
    async function handleAnalysisRequest(e) {
        e.preventDefault();

        if (fileUpload.files.length === 0) {
            alert('Harap pilih file data terlebih dahulu.');
            return;
        }

        const formData = new FormData();
        formData.append('file', fileUpload.files[0]);

        setLoadingState(true);
        resultsSection.classList.add('d-none');
        resultsContainer.innerHTML = '';

        try {
            const response = await fetch('/api/run_analysis', {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                body: formData,
            });

            const result = await response.json();

            if (!response.ok || result.error) {
                throw new Error(result.error || 'Terjadi kesalahan saat menjalankan analisis.');
            }
            
            displayClusteringResults(result);

        } catch (error) {
            showError(error.message);
        } finally {
            setLoadingState(false);
        }
    }

    function setLoadingState(isLoading) {
        submitButton.disabled = isLoading;
        submitSpinner.classList.toggle('d-none', !isLoading);
    }

    function showError(message) {
        const cleanMessage = message.replace(/Error in tryCatch\({.*\s*.*\s*.*\s*.*\s*.*\s*.*\s*.*\s*.*stop\(paste\("Gagal membaca file input:", e\$message\), call. = FALSE\)/, '');
        resultsContainer.innerHTML = `<div class="alert alert-danger">${cleanMessage}</div>`;
        resultsSection.classList.remove('d-none');
        resultsSection.scrollIntoView({ behavior: 'smooth' });
    }

        /**
         * Displays the clustering results in a table.
         * @param {Object} result_data The full result object from the backend, containing full_centroids, total_cluster_count, and display_data.
         */
        function displayClusteringResults(result_data) {
            // Extract data from the new backend response structure
            const full_centroids = result_data.full_centroids;
            const total_cluster_count = result_data.total_cluster_count;
            const display_data = result_data.display_data;
    
            if (!display_data || display_data.length === 0) {
                showError('Tidak ada hasil data untuk ditampilkan.');
                return;
            }
    
            const clusterCountText = `<p class="text-muted mt-3">Analisis menghasilkan ${total_cluster_count} cluster.</p>`;
    
            // 1. Create summary table using full_centroids from backend
            const centroidTableHtml = createTable(full_centroids);
            const centroidCardHtml = createResultCard(
                'Tabel Pengelompokan (Rata-rata per Cluster)',
                centroidTableHtml
            );
    
            // 2. Create main data table using display_data from backend
            const mainTableHtml = createTable(display_data);
            const infoText = '<p class="text-muted mt-2"><small>Hanya 10 baris data pertama yang ditampilkan.</small></p>';
            const mainContent = mainTableHtml + infoText;
            const mainCardHtml = createResultCard('Hasil Clustering FPCM (10 Baris Pertama)', mainContent);
    
            // 3. Combine and display
            resultsContainer.innerHTML = centroidCardHtml + mainCardHtml + clusterCountText;
            resultsSection.classList.remove('d-none');
            resultsSection.scrollIntoView({ behavior: 'smooth' });
        }    // --- HTML Rendering Helpers ---
    const createResultCard = (title, content) => `
        <div class="card shadow-sm mb-4">
            <div class="card-header"><h5>${title}</h5></div>
            <div class="card-body">${content}</div>
        </div>`;

    const createTable = (data, headers = null) => {
        if (!data || data.length === 0) return '<p>Tidak ada data untuk ditampilkan.</p>';
        
        const headerKeys = Object.keys(data[0]);
        const displayHeaders = headerKeys.map(h => h.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()));
        
        const headerRow = `<thead><tr>${displayHeaders.map(h => `<th>${h}</th>`).join('')}</tr></thead>`;
        
        const bodyRows = data.map(row => {
            const cells = headerKeys.map(key => {
                let value = row[key];
                if (typeof value === 'number') value = parseFloat(value.toFixed(4));
                return `<td>${value === null ? '' : value}</td>`;
            }).join('');
            return `<tr>${cells}</tr>`;
        }).join('');

        return `<div class="table-responsive"><table class="table table-striped table-hover">${headerRow}<tbody>${bodyRows}</tbody></table></div>`;
    };
});