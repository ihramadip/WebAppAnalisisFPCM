document.addEventListener('DOMContentLoaded', function () {
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');
    const analyzeBtn = document.getElementById('analyze-btn');
    const fileUpload = document.getElementById('file-upload');
    const fileNameDisplay = document.getElementById('file-name-display');
    const columnSelectionArea = document.getElementById('column-selection-area');
    const columnSelectors = document.getElementById('column-selectors');
    const analysisOptions = document.getElementById('analysis-options');
    const resultsContainer = document.getElementById('results-container');
    let currentAnalysisData = null;

    function formatNumber(value, digits = 4) {
        if (value === null || value === undefined || isNaN(value)) {
            return 'N/A';
        }
        return value.toFixed(digits);
    }

    fileUpload.addEventListener('change', async () => {
        if (fileUpload.files.length === 0) return;

        const file = fileUpload.files[0];
        fileNameDisplay.textContent = `File: ${file.name}`;
        const formData = new FormData();
        formData.append('file', file);

        columnSelectionArea.classList.add('d-none');
        resultsContainer.classList.add('d-none');
        analyzeBtn.disabled = true;

        try {
            const response = await fetch('/api/get-headers', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken
                },
                body: formData,
            });

            const headers = await response.json();
            if (!response.ok) {
                throw new Error(headers.error || 'Gagal mendapatkan header file.');
            }

            displayColumnSelectors(headers);
            displayAnalysisOptions();
        } catch (error) {
            alert(`Error: ${error.message}`);
        }
    });

    analyzeBtn.addEventListener('click', async () => {
        const file = fileUpload.files[0];
        const yCol = document.getElementById('y-variable-select').value;
        const xCols = Array.from(document.querySelectorAll('input[name="x-variables"]:checked')).map(cb => cb.value);
        const normalityTestMethod = document.getElementById('normality-test-select').value;

        if (!yCol || xCols.length === 0) {
            alert('Harap pilih variabel Y dan setidaknya satu variabel X.');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);
        formData.append('y_col', yCol);
        xCols.forEach(col => {
            formData.append('x_cols[]', col);
        });
        formData.append('normality_test_method', normalityTestMethod);

        resultsContainer.classList.add('d-none');
        
        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken
                },
                body: formData,
            });

            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.error || 'Terjadi kesalahan yang tidak diketahui.');
            }
            
            currentAnalysisData = result;
            displayResults(result);
            resultsContainer.classList.remove('d-none');

        } catch (error) {
            alert(`Error: ${error.message}`);
        }
    });

    function displayColumnSelectors(headers) {
        let yOptions = headers.map(h => `<option value="${h}">${h}</option>`).join('');
        let xOptions = headers.map(h => `
            <div class="form-check">
                <input class="form-check-input" type="checkbox" name="x-variables" value="${h}" id="x-check-${h}">
                <label class="form-check-label" for="x-check-${h}">${h}</label>
            </div>
        `).join('');

        columnSelectors.innerHTML = `
            <div class="mb-3">
                <label for="y-variable-select" class="form-label">Pilih Variabel Dependen (Y):</label>
                <select class="form-select" id="y-variable-select">
                    <option value="">-- Pilih Satu --</option>
                    ${yOptions}
                </select>
            </div>
            <div>
                <label class="form-label">Pilih Variabel Independen (X):</label>
                ${xOptions}
            </div>
        `;
        columnSelectionArea.classList.remove('d-none');

        document.getElementById('y-variable-select').addEventListener('change', validateSelections);
        document.querySelectorAll('input[name="x-variables"]').forEach(cb => {
            cb.addEventListener('change', validateSelections);
        });
    }

    function displayAnalysisOptions() {
        analysisOptions.innerHTML = `
            <div class="mb-3">
                <label for="normality-test-select" class="form-label">Metode Uji Normalitas:</label>
                <select class="form-select" id="normality-test-select">
                    <option value="auto">Pilih Otomatis</option>
                    <option value="shapiro">Shapiro-Wilk (untuk data < 50)</option>
                    <option value="kolmogorov">Kolmogorov-Smirnov (untuk data >= 50)</option>
                </select>
            </div>
        `;
    }

    function validateSelections() {
        const yCol = document.getElementById('y-variable-select').value;
        const xColsCount = document.querySelectorAll('input[name="x-variables"]:checked').length;
        analyzeBtn.disabled = !(yCol && xColsCount > 0);
    }

    function displayResults(data) {
        const resultDivs = ['descriptive-stats', 'outlier-report', 'normality-test-before', 'normality-plot-before', 'normality-test-after', 'normality-plot-after', 'hetero-test', 'hetero-plot', 'hetero-correction', 'multicollinearity-test', 'multicollinearity-solution', 'autocorrelation-test', 'model-summary', 'f-test', 't-test', 'regression-model'];
        resultDivs.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.innerHTML = '';
        });

        if(data.descriptive_stats) {
            let statsHtml = '';
            for (const [variable, stats] of Object.entries(data.descriptive_stats)) {
                statsHtml += `<h5 class="mt-4" style="border-bottom: 2px solid #eee; padding-bottom: 5px;">Variabel: ${variable}</h5>`;
                statsHtml += '<div class="table-responsive"><table class="table table-bordered table-striped table-sm" style="max-width: 500px;"><thead><tr><th>Statistik</th><th>Nilai</th></tr></thead><tbody>';
                for (const [statName, statValue] of Object.entries(stats)) {
                    if (statName !== 'interpretation') {
                        statsHtml += `<tr><td>${statName}</td><td>${formatNumber(statValue)}</td></tr>`;
                    }
                }
                statsHtml += '</tbody></table></div>';
                if (stats.interpretation && stats.interpretation.length > 0) {
                    statsHtml += '<div class="alert alert-light"><strong>Interpretasi Naratif:</strong><ul class="mb-0">';
                    stats.interpretation.forEach(line => {
                        statsHtml += `<li>${line}</li>`;
                    });
                    statsHtml += '</ul></div>';
                }
            }
            document.getElementById('descriptive-stats').innerHTML = statsHtml;
        }

        if(data.outlier_handling) {
            let outlierHtml = `<div class="alert alert-info"><h5 class="alert-heading">Penanganan Outlier</h5><p>Outlier telah dideteksi dan dihapus secara otomatis untuk meningkatkan kualitas model.</p><p>Indeks baris yang dihapus (Total): <strong>${data.outlier_handling.removed_indices_total.length > 0 ? data.outlier_handling.removed_indices_total.join(', ') : 'Tidak ada'}</strong></p><p>Jumlah data setelah pembersihan: <strong>${data.outlier_handling.remaining_data_count}</strong></p></div>`;
            if (Object.keys(data.outlier_handling.removed_indices_per_column).length > 0) {
                outlierHtml += `<h4>Indeks Baris yang Dihapus per Kolom:</h4><ul>`;
                for (const col in data.outlier_handling.removed_indices_per_column) {
                    outlierHtml += `<li><strong>${col}:</strong> ${data.outlier_handling.removed_indices_per_column[col].join(', ')}</li>`;
                }
                outlierHtml += `</ul>`;
            } else {
                outlierHtml += `<p>Tidak ada baris yang dihapus berdasarkan kriteria outlier per kolom.</p>`;
            }
            document.getElementById('outlier-report').innerHTML = outlierHtml;
        }

        

        if (data.normality_test) {
            const testData = data.normality_test;
            let narrativeHtml = `<h5>Langkah 1: Uji Normalitas Awal</h5><p>Metode yang digunakan: <strong>${testData.method}</strong></p><p>Hasil: Statistik=${formatNumber(testData.statistic)}, p-value=${formatNumber(testData.p_value)}</p>`;
            Plotly.newPlot(document.getElementById('normality-plot-before'), [{ y: testData.residuals, type: 'violin', box: { visible: true }, meanline: { visible: true }, name: 'Initial Residuals' }], { title: 'Distribusi Residual Awal' });

            if (testData.is_normal) {
                narrativeHtml += `<div class="alert alert-success mt-3"><strong>Interpretasi: Berhasil!</strong><br>Nilai p-value (${formatNumber(testData.p_value)}) > 0.05. Data residual sudah berdistribusi normal.</div>`;
            } else {
                narrativeHtml += `<div class="alert alert-warning mt-3"><strong>Interpretasi: Gagal</strong><br>Nilai p-value (${formatNumber(testData.p_value)}) <= 0.05. Data residual tidak berdistribusi normal. Sistem akan mencoba transformasi.</div>`;
                if (data.normality_transformation) {
                    const transData = data.normality_transformation;
                    narrativeHtml += `<hr><h5>Langkah 2: Transformasi Data</h5>`;
                    if (transData.transformation_applied !== 'None') {
                        narrativeHtml += `<p>Berdasarkan skewness residual awal (${formatNumber(transData.skewness)}), sistem menerapkan transformasi: <strong>${transData.transformation_applied}</strong>.</p>`;
                    } else {
                        narrativeHtml += `<div class="alert alert-warning">${transData.status_message || 'Sistem tidak dapat menemukan transformasi yang cocok.'}</div>`;
                    }
                }
                if (data.normality_test_after_transform) {
                    const testDataAfter = data.normality_test_after_transform;
                    narrativeHtml += `<hr><h5>Langkah 3: Uji Normalitas Ulang</h5><p>Hasil: Statistik=${formatNumber(testDataAfter.statistic)}, p-value=${formatNumber(testDataAfter.p_value)}</p>`;
                    Plotly.newPlot(document.getElementById('normality-plot-after'), [{ y: testDataAfter.residuals, type: 'violin', box: { visible: true }, meanline: { visible: true }, name: 'Transformed Residuals' }], { title: 'Distribusi Residual Setelah Transformasi' });
                    if (testDataAfter.is_normal) {
                        narrativeHtml += `<div class="alert alert-success mt-3"><strong>Interpretasi Akhir: Berhasil!</strong><br>Setelah transformasi, p-value (${formatNumber(testDataAfter.p_value)}) > 0.05. Data residual sekarang normal.</div>`;
                    } else {
                        narrativeHtml += `<div class="alert alert-danger mt-3"><strong>Interpretasi Akhir: Gagal</strong><br>Meskipun transformasi dilakukan, p-value (${formatNumber(testDataAfter.p_value)}) masih <= 0.05.</div>`;
                    }
                }
            }
            document.getElementById('normality-test-before').innerHTML = narrativeHtml;
        }

        if(data.heteroscedasticity_test) {
            const heteroData = data.heteroscedasticity_test;
            let heteroHtml = `<h5>Hasil Uji Breusch-Pagan</h5><ul class="list-group list-group-flush mb-3"><li class="list-group-item"><strong>LM-Statistik:</strong> ${formatNumber(heteroData.lm_statistic)} (p-value: ${formatNumber(heteroData.lm_p_value)})</li><li class="list-group-item"><strong>F-Statistik:</strong> ${formatNumber(heteroData.f_statistic)} (p-value: ${formatNumber(heteroData.f_p_value)})</li></ul>`;
            if(heteroData.is_homoscedastic) {
                heteroHtml += `<div class="alert alert-success"><strong>Interpretasi: Berhasil!</strong><br>Tidak ada masalah heteroskedastisitas.</div>`;
            } else {
                heteroHtml += `<div class="alert alert-warning"><strong>Interpretasi: Gagal!</strong><br>Terdeteksi adanya masalah heteroskedastisitas. Sistem akan mencoba perbaikan.</div>`;
            }
            document.getElementById('hetero-test').innerHTML = heteroHtml;

            if(data.heteroscedasticity_correction) {
                const correctionData = data.heteroscedasticity_correction;
                let correctionHtml = `<h5>Penanganan Otomatis Heteroskedastisitas</h5>`;
                if (correctionData.transformation_attempt) {
                    const transAttempt = correctionData.transformation_attempt;
                    correctionHtml += `<div class="alert alert-info"><p class="fw-bold">Upaya Transformasi (Y): ${transAttempt.method}</p><p>Status: ${transAttempt.status}</p><p>${transAttempt.message}</p></div>`;
                }
                if (correctionData.wls_attempt) {
                    const wlsAttempt = correctionData.wls_attempt;
                    correctionHtml += `<div class="alert alert-info"><p class="fw-bold">Upaya WLS / Robust Errors: ${wlsAttempt.method}</p><p>Status: ${wlsAttempt.status}</p><p>${wlsAttempt.message}</p></div>`;
                }
                let alertClass = correctionData.status.includes('Success') ? 'alert-success' : 'alert-danger';
                correctionHtml += `<div class="alert ${alertClass}"><p class="fw-bold">Metode Final: ${correctionData.method_used}</p><p>${correctionData.message}</p></div>`;
                document.getElementById('hetero-correction').innerHTML = correctionHtml;
            }
        }

        if(data.predicted_values && data.residuals_final) {
             Plotly.newPlot(document.getElementById('hetero-plot'), [{ x: data.predicted_values, y: data.residuals_final, mode: 'markers', type: 'scatter' }], { title: 'Scatterplot Residuals vs. Predicted Values', xaxis: {title: 'Predicted Values'}, yaxis: {title: 'Final Residuals'} });
        }

        if (data.multicollinearity) {
            const multiData = data.multicollinearity;
            let vifHtml = '<h5>Hasil Uji VIF (Sebelum Penanganan)</h5><div class="table-responsive"><table class="table table-bordered table-sm"><thead><tr><th>Variabel</th><th>VIF</th></tr></thead><tbody>';
            if (multiData.vif_table_before && multiData.vif_table_before.length > 0) {
                multiData.vif_table_before.forEach(item => {
                    vifHtml += `<tr><td>${item.feature}</td><td>${formatNumber(item.VIF)}</td></tr>`;
                });
            } else {
                vifHtml += '<tr><td colspan="2">Tidak dapat dihitung.</td></tr>';
            }
            vifHtml += '</tbody></table></div>';
            document.getElementById('multicollinearity-test').innerHTML = vifHtml;

            if (multiData.has_multicollinearity_initial) {
                document.getElementById('multicollinearity-test').innerHTML += `<div class="alert alert-warning"><strong>Deteksi Awal:</strong> Ditemukan VIF > 10. Sistem memulai perbaikan.</div>`;
                let solutionHtml = '<h5>Penanganan Otomatis Multikolinearitas</h5>';
                if (multiData.correction_attempts && multiData.correction_attempts.length > 0) {
                    multiData.correction_attempts.forEach(attempt => {
                        let alertClass = 'alert-info';
                        if (attempt.status === 'Berhasil') alertClass = 'alert-success';
                        if (attempt.status === 'Gagal') alertClass = 'alert-danger';
                        solutionHtml += `<div class="alert ${alertClass} my-3"><p class="fw-bold mb-1">Metode: ${attempt.method}</p><p class="mb-1"><strong>Status:</strong> ${attempt.status}</p><p class="mb-0"><em>${attempt.message}</em></p></div>`;
                    });
                }
                if(multiData.final_correction_summary) {
                    const summary = multiData.final_correction_summary;
                    let summaryAlertClass = summary.status === 'Berhasil' ? 'alert-success' : 'alert-danger';
                    solutionHtml += `<hr><h5>Ringkasan Akhir</h5><div class="alert ${summaryAlertClass}"><p class="fw-bold mb-1">Status: ${summary.status}</p><p class="mb-0"><em>${summary.message}</em></p></div>`;
                }
                if(multiData.vif_table_final && multiData.vif_table_final.length > 0) {
                    solutionHtml += '<h5>Hasil Uji VIF (Setelah Penanganan)</h5><div class="table-responsive"><table class="table table-bordered table-sm"><thead><tr><th>Variabel</th><th>VIF</th></tr></thead><tbody>';
                    multiData.vif_table_final.forEach(item => {
                        solutionHtml += `<tr><td>${item.feature}</td><td>${formatNumber(item.VIF)}</td></tr>`;
                    });
                    solutionHtml += '</tbody></table></div>';
                }
                document.getElementById('multicollinearity-solution').innerHTML = solutionHtml;
            } else if (multiData.vif_table_before && multiData.vif_table_before.length > 0) {
                document.getElementById('multicollinearity-test').innerHTML += `<div class="alert alert-success"><strong>Interpretasi: Berhasil!</strong><br>Semua nilai VIF di bawah 10, tidak ada masalah multikolinearitas.</div>`;
            }
        }

        if (data.autocorrelation_test) {
            const testData = data.autocorrelation_test;
            let autoHtml = `<h5>Langkah 1: Uji Autokorelasi Awal (Durbin-Watson)</h5>`;
            if (testData.statistic !== null) {
                autoHtml += `<p>Statistik Durbin-Watson: <strong>${formatNumber(testData.statistic)}</strong></p>`;
            } else if (testData.message) {
                autoHtml += `<p>${testData.message}</p>`;
            }

            if (!testData.is_autocorrelated) {
                autoHtml += `<div class="alert alert-success"><strong>Interpretasi: Berhasil!</strong><br>Nilai statistik berada dalam rentang aman.</div>`;
            } else {
                autoHtml += `<div class="alert alert-warning"><strong>Interpretasi: Gagal!</strong><br>Nilai statistik berada di luar rentang aman, mengindikasikan autokorelasi.</div>`;
                if (data.autocorrelation_correction) {
                    const correctionData = data.autocorrelation_correction;
                    autoHtml += `<hr><h5>Langkah 2: Penanganan Otomatis</h5><div class="alert ${correctionData.status === 'Success' ? 'alert-success' : 'alert-danger'}"><p class="fw-bold">Metode: ${correctionData.method_used}</p><p>${correctionData.message}</p></div>`;
                }
                if (data.autocorrelation_test_after_correction) {
                    const testDataAfter = data.autocorrelation_test_after_correction;
                    autoHtml += `<hr><h5>Langkah 3: Uji Ulang</h5>`;
                    if (testDataAfter.statistic !== null) {
                        autoHtml += `<p>Statistik Durbin-Watson Setelah Koreksi: <strong>${formatNumber(testDataAfter.statistic)}</strong></p>`;
                    } else if (testDataAfter.message) {
                        autoHtml += `<p>${testDataAfter.message}</p>`;
                    }

                    if (!testDataAfter.is_autocorrelated) {
                        autoHtml += `<div class="alert alert-success"><strong>Interpretasi Akhir: Berhasil!</strong><br>Masalah autokorelasi teratasi.</div>`;
                    } else {
                        autoHtml += `<div class="alert alert-danger"><strong>Interpretasi Akhir: Gagal</strong><br>Masalah autokorelasi masih ada.</div>`;
                    }
                }
            }
            document.getElementById('autocorrelation-test').innerHTML = autoHtml;
        }

        if(data.model_summary) {
            const summaryData = data.model_summary;
            let rSquaredInterpretation = `Artinya, sekitar <strong>${formatNumber(summaryData.r_squared * 100, 2)}%</strong> variabilitas dalam variabel dependen (Y) dapat dijelaskan oleh variabel independen.`;
            document.getElementById('model-summary').innerHTML = `<p><strong>R-squared:</strong> ${formatNumber(summaryData.r_squared)} | <strong>Adjusted R-squared:</strong> ${formatNumber(summaryData.adj_r_squared)}</p><div class="alert alert-light">${rSquaredInterpretation}</div>`;
        }

        if(data.f_test_summary) {
            const fTestData = data.f_test_summary;
            let fTestHtml = `<p>F-statistik: ${formatNumber(fTestData.f_statistic)}, p-value: ${formatNumber(fTestData.p_value)}</p>`;
            if(fTestData.is_significant) {
                 fTestHtml += `<div class="alert alert-success"><strong>Interpretasi: Model Valid!</strong><br>Nilai p-value Uji F < 0.05. Model regresi valid.</div>`;
            } else {
                 fTestHtml += `<div class="alert alert-danger"><strong>Interpretasi: Model Tidak Valid!</strong><br>Nilai p-value Uji F >= 0.05. Model regresi tidak valid.</div>`;
            }
            document.getElementById('f-test').innerHTML = fTestHtml;
        }

        if(data.t_test) {
            let tTestHtml = '<div class="table-responsive"><table class="table table-bordered"><thead><tr><th>Variabel</th><th>Koefisien</th><th>Std. Error</th><th>t-statistik</th><th>P-value</th><th>CI 2.5%</th><th>CI 97.5%</th></tr></thead><tbody>';
            let significant_vars = [];
            data.t_test.forEach(row => {
                if (row['Variable'] !== 'const' && row['P>|t|'] <= 0.05) {
                    significant_vars.push(row['Variable']);
                }
                tTestHtml += `<tr><td>${row['Variable']}</td><td>${formatNumber(row['Coef.'])}</td><td>${formatNumber(row['Std.Err.'])}</td><td>${formatNumber(row['t'])}</td><td>${formatNumber(row['P>|t|'])}</td><td>${formatNumber(row['[0.025]'])}</td><td>${formatNumber(row['0.975]'])}</td></tr>`;
            });
            tTestHtml += '</tbody></table></div>';
            if (significant_vars.length > 0) {
                tTestHtml += `<div class="alert alert-success"><strong>Interpretasi:</strong> Variabel berikut berpengaruh signifikan secara parsial: <strong>${significant_vars.join(', ')}</strong>.</div>`;
            } else {
                 tTestHtml += `<div class="alert alert-warning"><strong>Interpretasi:</strong> Tidak ada variabel independen yang berpengaruh signifikan.</div>`;
            }
            document.getElementById('t-test').innerHTML = tTestHtml;
        }

        if(data.regression_model) {
            let regHtml = `<h4>Model Persamaan Regresi Final:</h4>`;
            if (data.regression_model.model_type) {
                regHtml += `<div class="alert alert-info"><strong>Catatan Model:</strong> Persamaan didasarkan pada model <strong>${data.regression_model.model_type}</strong>.</div>`;
            }
            regHtml += `<p class="lead bg-light p-3 rounded mt-3"><code>${data.regression_model.equation}</code></p>`;
            const coeffs = data.regression_model.coefficients;
            const yVar = (data.normality_transformation && data.normality_transformation.transformation_applied !== 'None') ? data.normality_transformation.y_col : (data.y_col || 'Y');
            let interpretationHtml = '<div class="alert alert-light mt-3"><h5>Interpretasi Koefisien:</h5><ul>';
            if (coeffs.const) {
                interpretationHtml += `<li><strong>Konstanta:</strong> Sebesar <strong>${formatNumber(coeffs.const)}</strong>. Ini adalah nilai prediksi <strong>${yVar}</strong> saat semua variabel independen bernilai 0.</li>`;
            }
            for (const [variable, coeff] of Object.entries(coeffs)) {
                if (variable !== 'const') {
                    interpretationHtml += `<li><strong>${variable}:</strong> Setiap kenaikan 1 unit akan ${coeff >= 0 ? 'menaikkan' : 'menurunkan'} <strong>${yVar}</strong> sebesar <strong>${formatNumber(Math.abs(coeff))}</strong>.</li>`;
                }
            }
            interpretationHtml += '</ul></div>';
            regHtml += interpretationHtml;
            document.getElementById('regression-model').innerHTML = regHtml;
        }

        const downloadBtn = document.getElementById('download-pdf-btn');
        downloadBtn.classList.remove('d-none');
        const newDownloadBtn = downloadBtn.cloneNode(true);
        downloadBtn.parentNode.replaceChild(newDownloadBtn, downloadBtn);
        newDownloadBtn.addEventListener('click', async () => {
            newDownloadBtn.disabled = true;
            newDownloadBtn.textContent = 'Membuat PDF...';
            try {
                const response = await fetch('/api/generate-pdf', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken
                    },
                    body: JSON.stringify(data)
                });
                if (!response.ok) {
                    throw new Error((await response.json()).error || 'Gagal membuat PDF.');
                }
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'laporan_analisis_regresi.pdf';
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                document.body.removeChild(a);
            } catch (error) {
                alert(`Error: ${error.message}`);
            } finally {
                newDownloadBtn.disabled = false;
                newDownloadBtn.textContent = 'Unduh Laporan PDF';
            }
        });
    }

    
});
