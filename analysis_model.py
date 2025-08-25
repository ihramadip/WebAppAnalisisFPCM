import pandas as pd
import numpy as np
import statsmodels.api as sm
from sklearn.linear_model import RidgeCV
from sklearn.metrics import r2_score
from sklearn.preprocessing import SplineTransformer
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson
from statsmodels.stats.diagnostic import het_breuschpagan, linear_reset
from scipy import stats
from scipy.special import logit
import json

# Helper to convert numpy types to native python types
class NpEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, np.bool_):
            return bool(obj)
        return super(NpEncoder, self).default(obj)

def interpret_descriptive_stats(stats):
    """Generates a narrative interpretation of descriptive statistics."""
    narrative = []
    mean = stats.get('Mean')
    median = stats.get('Median')
    std_dev = stats.get('Standard Deviation')
    skew = stats.get('Skewness')
    kurt = stats.get('Kurtosis')

    # 1. Central Tendency
    if mean is not None and median is not None:
        if abs(mean - median) < 0.1 * abs(mean):
            narrative.append(f"Nilai rata-rata (Mean: {mean:.2f}) dan nilai tengah (Median: {median:.2f}) hampir sama, menunjukkan distribusi data yang cenderung simetris.")
        elif mean > median:
            narrative.append(f"Rata-rata (Mean: {mean:.2f}) lebih besar dari median ({median:.2f}), yang mengindikasikan kemungkinan adanya beberapa nilai sangat tinggi yang membuat distribusi miring ke kanan (positive skew).")
        else:
            narrative.append(f"Rata-rata (Mean: {mean:.2f}) lebih kecil dari median ({median:.2f}), yang mengindikasikan kemungkinan adanya beberapa nilai sangat rendah yang membuat distribusi miring ke kiri (negative skew).")

    # 2. Dispersion
    if std_dev is not None and mean is not None and mean != 0:
        # Coefficient of Variation as a simple measure
        cv = std_dev / abs(mean)
        if cv < 0.1:
             narrative.append(f"Standar deviasi ({std_dev:.2f}) sangat kecil dibandingkan rata-rata, yang berarti data sangat terkonsentrasi di sekitar nilai rata-rata.")
        elif cv < 0.3:
             narrative.append(f"Standar deviasi ({std_dev:.2f}) relatif moderat, menunjukkan sebaran data yang tidak terlalu lebar.")
        else:
             narrative.append(f"Standar deviasi ({std_dev:.2f}) cukup besar, menunjukkan adanya variasi atau sebaran yang signifikan dalam data.")

    # 3. Shape
    if skew is not None:
        if abs(skew) < 0.5:
            narrative.append(f"Nilai skewness ({skew:.2f}) mendekati 0, menandakan distribusi yang sebagian besar simetris.")
        elif skew >= 0.5 and skew <= 1.0:
            narrative.append(f"Data menunjukkan kemiringan positif yang moderat (skewness: {skew:.2f}).")
        elif skew <= -0.5 and skew >= -1.0:
            narrative.append(f"Data menunjukkan kemiringan negatif yang moderat (skewness: {skew:.2f}).")
        elif skew > 1.0:
            narrative.append(f"Data sangat miring ke kanan (skewness: {skew:.2f}), ditarik oleh nilai-nilai ekstrem yang tinggi.")
        else: # skew < -1.0
            narrative.append(f"Data sangat miring ke kiri (skewness: {skew:.2f}), ditarik oleh nilai-nilai ekstrem yang rendah.")

    if kurt is not None:
        # Note: This is excess kurtosis (Fisher's definition), where 0 is normal.
        if abs(kurt) < 1:
            narrative.append(f"Kurtosis ({kurt:.2f}) berada dalam rentang normal, menunjukkan puncak distribusi yang tidak terlalu datar atau runcing (mesokurtic).")
        elif kurt >= 1:
            narrative.append(f"Kurtosis ({kurt:.2f}) tergolong tinggi, menunjukkan puncak distribusi yang lebih runcing dan ekor yang lebih tebal daripada distribusi normal (leptokurtic).")
        else: # kurt < -1
            narrative.append(f"Kurtosis ({kurt:.2f}) tergolong rendah, menunjukkan puncak distribusi yang lebih datar dan ekor yang lebih tipis daripada distribusi normal (platykurtic).")
            
    return narrative

def calculate_descriptive_stats(df, columns):
    stats_summary = {}
    for col in columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            desc = df[col].describe()
            stats_dict = {
                'Mean': float(desc.get('mean', 0)),
                'Median': float(desc.get('50%', 0)),
                'Standard Deviation': float(desc.get('std', 0)),
                'Variance': float(df[col].var()),
                'Minimum': float(desc.get('min', 0)),
                'Maximum': float(desc.get('max', 0)),
                'Range': float(desc.get('max', 0) - desc.get('min', 0)),
                'Interquartile Range (IQR)': float(desc.get('75%', 0) - desc.get('25%', 0)),
                'Skewness': float(df[col].skew()),
                'Kurtosis': float(df[col].kurt()) # This is excess kurtosis
            }
            stats_dict['interpretation'] = interpret_descriptive_stats(stats_dict)
            stats_summary[col] = stats_dict
    return stats_summary

def detect_outliers_iqr(df, column):
    Q1 = df[column].quantile(0.25)
    Q3 = df[column].quantile(0.75)
    IQR = Q3 - Q1
    lower_bound = Q1 - 1.5 * IQR
    upper_bound = Q3 + 1.5 * IQR
    outliers = df[(df[column] < lower_bound) | (df[column] > upper_bound)]
    return outliers

def run_full_analysis(df, y_col, x_cols, normality_test_method='auto'):
    results = {}
    all_vars = [y_col] + x_cols

    # --- 1. Descriptive Statistics (on original data) ---
    results['descriptive_stats'] = calculate_descriptive_stats(df, all_vars)

    # --- 2. Outlier Detection & Removal ---
    all_outlier_indices = set()
    removed_indices_per_column = {} 

    for col in all_vars:
        outliers = detect_outliers_iqr(df, col)
        col_outlier_indices = outliers.index.tolist()
        
        if col_outlier_indices:
            removed_indices_per_column[col] = sorted(col_outlier_indices)
            all_outlier_indices.update(col_outlier_indices)
    
    removed_indices_total = sorted(list(all_outlier_indices))
    df_cleaned = df.drop(index=removed_indices_total)
    
    results['outlier_handling'] = {
        'removed_indices_total': removed_indices_total,
        'removed_indices_per_column': removed_indices_per_column,
        'original_data_count': len(df),
        'remaining_data_count': len(df_cleaned)
    }

    # --- Prepare data for regression ---
    y = df_cleaned[y_col]
    X = df_cleaned[x_cols]
    
    # --- 3. Initial Model Fit & Normality Test ---
    X_with_const = sm.add_constant(X, has_constant='add')
    model = sm.OLS(y, X_with_const).fit()
    initial_residuals = model.resid

    # Decide which normality test to use
    n_samples = len(df_cleaned)
    test_to_use = normality_test_method
    if test_to_use == 'auto':
        test_to_use = 'shapiro' if n_samples < 50 else 'kolmogorov'

    if test_to_use == 'shapiro':
        stat, p_val = stats.shapiro(initial_residuals)
        method_name = 'Shapiro-Wilk'
    else: # kolmogorov
        stat, p_val = sm.stats.diagnostic.lilliefors(initial_residuals, dist='norm', pvalmethod='table')
        method_name = 'Kolmogorov-Smirnov (Lilliefors Corrected)'

    is_normal = p_val > 0.05
    results['normality_test'] = {
        'method': method_name,
        'statistic': stat,
        'p_value': p_val,
        'is_normal': is_normal,
        'residuals': initial_residuals.tolist()
    }

    y_transformed = y

    # --- 5. Automatic Normality Transformation (if needed) ---
    if not is_normal:
        # ... (rest of the function remains the same)
        skewness = initial_residuals.skew()
        transformation_applied = "None"
        y_transformed_final = y # Use a final variable for the transformed y
        is_normal_after_transform = False

        # --- Attempt 1: Skewness-based transformations ---
        y_after_skew = y
        skew_transform_name = "None"
        can_sqrt = y.min() >= 0
        can_log = y.min() > 0
        if skewness > 0.5:
            if can_log:
                y_after_skew = np.log1p(y)
                skew_transform_name = f"Log (log1p) of {y_col}"
            elif can_sqrt:
                y_after_skew = np.sqrt(y)
                skew_transform_name = f"Square Root of {y_col}"
        elif skewness < -0.5:
            reflected_y = (y.max() + 1) - y
            if reflected_y.min() > 0:
                y_after_skew = np.log1p(reflected_y)
                skew_transform_name = f"Reflected Log of {y_col}"
            elif reflected_y.min() >= 0:
                y_after_skew = np.sqrt(reflected_y)
                skew_transform_name = f"Reflected Square Root of {y_col}"
        
        if skew_transform_name != "None":
            model_after_attempt = sm.OLS(y_after_skew, X_with_const).fit()
            residuals_after_attempt = model_after_attempt.resid
            if test_to_use == 'shapiro':
                _, p_val_after = stats.shapiro(residuals_after_attempt)
            else: # Use kstest for post-transform check, as per original logic
                _, p_val_after = stats.kstest(residuals_after_attempt, 'norm', args=(residuals_after_attempt.mean(), residuals_after_attempt.std()))
            if p_val_after > 0.05:
                is_normal_after_transform = True
                transformation_applied = skew_transform_name
                y_transformed_final = y_after_skew

        # --- Attempt 2: Box-Cox Transformation (if previous attempts failed) ---
        if not is_normal_after_transform and y.min() > 0:
            try:
                y_boxcox, optimal_lambda = stats.boxcox(y)
                model_after_attempt = sm.OLS(y_boxcox, X_with_const).fit()
                residuals_after_attempt = model_after_attempt.resid
                if test_to_use == 'shapiro':
                    _, p_val_after = stats.shapiro(residuals_after_attempt)
                else: # Use kstest for post-transform check
                    _, p_val_after = stats.kstest(residuals_after_attempt, 'norm', args=(residuals_after_attempt.mean(), residuals_after_attempt.std()))
                if p_val_after > 0.05:
                    is_normal_after_transform = True
                    transformation_applied = f"Box-Cox (λ={optimal_lambda:.4f}) on {y_col}"
                    y_transformed_final = pd.Series(y_boxcox, index=y.index)
            except Exception:
                pass # Fail silently and move to next

        # --- Attempt 3: Cube Root Transformation (if previous attempts failed) ---
        if not is_normal_after_transform:
            y_cuberoot = np.cbrt(y)
            model_after_attempt = sm.OLS(y_cuberoot, X_with_const).fit()
            residuals_after_attempt = model_after_attempt.resid
            if test_to_use == 'shapiro':
                _, p_val_after = stats.shapiro(residuals_after_attempt)
            else: # Use kstest for post-transform check
                _, p_val_after = stats.kstest(residuals_after_attempt, 'norm', args=(residuals_after_attempt.mean(), residuals_after_attempt.std()))
            if p_val_after > 0.05:
                is_normal_after_transform = True
                transformation_applied = f"Cube Root of {y_col}"
                y_transformed_final = y_cuberoot

        # --- Final result storage ---
        transformation_status_message = ""
        if not is_normal_after_transform:
            transformation_applied = "None"
            transformation_status_message = "Sistem telah mencoba transformasi Log, Akar Kuadrat, Box-Cox, dan Akar Pangkat Tiga, namun tidak ada yang berhasil menormalkan data."
        
        results['normality_transformation'] = {
            'y_col': y_col,
            'skewness': skewness,
            'transformation_applied': transformation_applied,
            'status_message': transformation_status_message
        }

        if is_normal_after_transform:
            y_transformed = y_transformed_final
            model = sm.OLS(y_transformed, X_with_const).fit()
            transformed_residuals = model.resid
            if test_to_use == 'shapiro':
                stat_after, p_val_after = stats.shapiro(transformed_residuals)
            else: # Use kstest for final stats, to be consistent
                stat_after, p_val_after = stats.kstest(transformed_residuals, 'norm', args=(transformed_residuals.mean(), transformed_residuals.std()))
            results['normality_test_after_transform'] = {
                'method': method_name,
                'statistic': stat_after,
                'p_value': p_val_after,
                'is_normal': True,
                'residuals': transformed_residuals.tolist()
            }
        else:
            # If no transformation worked, revert to original model and y
            y_transformed = y
            model = sm.OLS(y, X_with_const).fit()

    # --- 6. Classical Assumption Tests (using the final model) ---
    y_for_assumptions = y_transformed
    
    initial_assumption_model = model
    final_residuals = initial_assumption_model.resid
    
    bp_test = het_breuschpagan(final_residuals, initial_assumption_model.model.exog)
    is_homoscedastic = bool(bp_test[1] > 0.05)
    results['heteroscedasticity_test'] = {
        'lm_statistic': float(bp_test[0]),
        'lm_p_value': float(bp_test[1]),
        'f_statistic': float(bp_test[2]),
        'f_p_value': float(bp_test[3]),
        'is_homoscedastic': is_homoscedastic
    }

    # ... (rest of the function remains the same)
    if not is_homoscedastic:
        hetero_correction_details = {
            "correction_attempted": True,
            "method_used": "None",
            "status": "Pending",
            "message": "",
            "transformation_attempt": None, # New field for transformation details
            "wls_attempt": None # New field for WLS/HCSE details
        }
        
        y_current_for_hetero_correction = y_for_assumptions
        model_current_for_hetero_correction = initial_assumption_model
        
        # --- Attempt 1: Transformation ---
        transformation_applied_for_hetero = "None"
        if y_for_assumptions.min() > 0: # Can only log-transform positive values
            try:
                y_transformed_for_hetero = np.log(y_for_assumptions)
                model_transformed = sm.OLS(y_transformed_for_hetero, X_with_const).fit()
                bp_test_transformed = het_breuschpagan(model_transformed.resid, model_transformed.model.exog)
                is_homoscedastic_transformed = bool(bp_test_transformed[1] > 0.05)

                hetero_correction_details["transformation_attempt"] = {
                    "method": "Log Transformation (Y)",
                    "status": "Success",
                    "message": "Log transformation applied to Y.",
                    "bp_test_after_transform": {
                        'lm_statistic': float(bp_test_transformed[0]),
                        'lm_p_value': float(bp_test_transformed[1]),
                        'f_statistic': float(bp_test_transformed[2]),
                        'f_p_value': float(bp_test_transformed[3]),
                        'is_homoscedastic': is_homoscedastic_transformed
                    }
                }

                if is_homoscedastic_transformed:
                    model = model_transformed # Update the main model
                    y_current_for_hetero_correction = y_transformed_for_hetero
                    hetero_correction_details["method_used"] = "Log Transformation (Y)"
                    hetero_correction_details["status"] = "Success"
                    hetero_correction_details["message"] = "Heteroscedasticity resolved by Log Transformation of Y."
                else:
                    hetero_correction_details["transformation_attempt"]["status"] = "Failed"
                    hetero_correction_details["transformation_attempt"]["message"] = "Log transformation did not resolve heteroscedasticity."

            except Exception as e:
                hetero_correction_details["transformation_attempt"] = {
                    "method": "Log Transformation (Y)",
                    "status": "Failed",
                    "message": f"Log transformation failed: {str(e)}"
                }
        else:
            hetero_correction_details["transformation_attempt"] = {
                "method": "Log Transformation (Y)",
                "status": "Skipped",
                "message": "Log transformation skipped as Y contains non-positive values."
            }

        # If log transformation failed or was skipped, try Square Root Transformation
        if hetero_correction_details["transformation_attempt"]["status"] != "Success":
            if y_for_assumptions.min() >= 0: # Can only sqrt-transform non-negative values
                try:
                    y_transformed_for_hetero_sqrt = np.sqrt(y_for_assumptions)
                    model_transformed_sqrt = sm.OLS(y_transformed_for_hetero_sqrt, X_with_const).fit()
                    bp_test_transformed_sqrt = het_breuschpagan(model_transformed_sqrt.resid, model_transformed_sqrt.model.exog)
                    is_homoscedastic_transformed_sqrt = bool(bp_test_transformed_sqrt[1] > 0.05)

                    hetero_correction_details["transformation_attempt"] = {
                        "method": "Square Root Transformation (Y)",
                        "status": "Success",
                        "message": "Square Root transformation applied to Y.",
                        "bp_test_after_transform": {
                            'lm_statistic': float(bp_test_transformed_sqrt[0]),
                            'lm_p_value': float(bp_test_transformed_sqrt[1]),
                            'f_statistic': float(bp_test_transformed_sqrt[2]),
                            'f_p_value': float(bp_test_transformed_sqrt[3]),
                            'is_homoscedastic': is_homoscedastic_transformed_sqrt
                        }
                    }

                    if is_homoscedastic_transformed_sqrt:
                        model = model_transformed_sqrt # Update the main model
                        y_current_for_hetero_correction = y_transformed_for_hetero_sqrt
                        hetero_correction_details["method_used"] = "Square Root Transformation (Y)"
                        hetero_correction_details["status"] = "Success"
                        hetero_correction_details["message"] = "Heteroscedasticity resolved by Square Root Transformation of Y."
                    else:
                        hetero_correction_details["transformation_attempt"]["status"] = "Failed"
                        hetero_correction_details["transformation_attempt"]["message"] = "Square Root transformation did not resolve heteroscedasticity."

                except Exception as e:
                    hetero_correction_details["transformation_attempt"] = {
                        "method": "Square Root Transformation (Y)",
                        "status": "Failed",
                        "message": f"Square Root transformation failed: {str(e)}"
                    }
            else:
                hetero_correction_details["transformation_attempt"] = {
                    "method": "Square Root Transformation (Y)",
                    "status": "Skipped",
                    "message": "Square Root transformation skipped as Y contains negative values."
                }

        # --- Attempt 3: Inverse Transformation if Sqrt failed or was skipped ---
        if hetero_correction_details["transformation_attempt"]["status"] != "Success":
            if (y_for_assumptions != 0).all(): # Can only do this if Y is not zero
                try:
                    y_transformed_for_hetero_inv = 1 / y_for_assumptions
                    model_transformed_inv = sm.OLS(y_transformed_for_hetero_inv, X_with_const).fit()
                    bp_test_transformed_inv = het_breuschpagan(model_transformed_inv.resid, model_transformed_inv.model.exog)
                    is_homoscedastic_transformed_inv = bool(bp_test_transformed_inv[1] > 0.05)

                    hetero_correction_details["transformation_attempt"] = {
                        "method": "Inverse Transformation (1/Y)",
                        "status": "Success",
                        "message": "Inverse transformation (1/Y) applied to Y.",
                        "bp_test_after_transform": {
                            'lm_statistic': float(bp_test_transformed_inv[0]),
                            'lm_p_value': float(bp_test_transformed_inv[1]),
                            'f_statistic': float(bp_test_transformed_inv[2]),
                            'f_p_value': float(bp_test_transformed_inv[3]),
                            'is_homoscedastic': is_homoscedastic_transformed_inv
                        }
                    }

                    if is_homoscedastic_transformed_inv:
                        model = model_transformed_inv # Update the main model
                        y_current_for_hetero_correction = y_transformed_for_hetero_inv
                        hetero_correction_details["method_used"] = "Inverse Transformation (1/Y)"
                        hetero_correction_details["status"] = "Success"
                        hetero_correction_details["message"] = "Heteroscedasticity resolved by Inverse Transformation of Y."
                    else:
                        hetero_correction_details["transformation_attempt"]["status"] = "Failed"
                        hetero_correction_details["transformation_attempt"]["message"] = "Inverse transformation did not resolve heteroscedasticity."

                except Exception as e:
                    hetero_correction_details["transformation_attempt"] = {
                        "method": "Inverse Transformation (1/Y)",
                        "status": "Failed",
                        "message": f"Inverse transformation failed: {str(e)}"
                    }
            else:
                hetero_correction_details["transformation_attempt"] = {
                    "method": "Inverse Transformation (1/Y)",
                    "status": "Skipped",
                    "message": "Inverse transformation skipped as Y contains zero values."
                }

        # --- Attempt 4: Box-Cox Transformation if Inverse failed or was skipped ---
        if hetero_correction_details["transformation_attempt"]["status"] != "Success":
            if (y_for_assumptions > 0).all(): # Box-Cox requires strictly positive values
                try:
                    y_boxcox, optimal_lambda = stats.boxcox(y_for_assumptions)
                    
                    model_transformed_boxcox = sm.OLS(y_boxcox, X_with_const).fit()
                    bp_test_transformed_boxcox = het_breuschpagan(model_transformed_boxcox.resid, model_transformed_boxcox.model.exog)
                    is_homoscedastic_transformed_boxcox = bool(bp_test_transformed_boxcox[1] > 0.05)

                    hetero_correction_details["transformation_attempt"] = {
                        "method": f"Box-Cox Transformation (λ={optimal_lambda:.4f})",
                        "status": "Success",
                        "message": f"Box-Cox transformation applied to Y with optimal lambda = {optimal_lambda:.4f}.",
                        "bp_test_after_transform": {
                            'lm_statistic': float(bp_test_transformed_boxcox[0]),
                            'lm_p_value': float(bp_test_transformed_boxcox[1]),
                            'f_statistic': float(bp_test_transformed_boxcox[2]),
                            'f_p_value': float(bp_test_transformed_boxcox[3]),
                            'is_homoscedastic': is_homoscedastic_transformed_boxcox
                        }
                    }

                    if is_homoscedastic_transformed_boxcox:
                        model = model_transformed_boxcox # Update the main model
                        y_current_for_hetero_correction = y_boxcox
                        hetero_correction_details["method_used"] = f"Box-Cox Transformation (λ={optimal_lambda:.4f})"
                        hetero_correction_details["status"] = "Success"
                        hetero_correction_details["message"] = f"Heteroscedasticity resolved by Box-Cox Transformation with λ = {optimal_lambda:.4f}."
                    else:
                        hetero_correction_details["transformation_attempt"]["status"] = "Failed"
                        hetero_correction_details["transformation_attempt"]["message"] = "Box-Cox transformation did not resolve heteroscedasticity."

                except Exception as e:
                    hetero_correction_details["transformation_attempt"] = {
                        "method": "Box-Cox Transformation",
                        "status": "Failed",
                        "message": f"Box-Cox transformation failed: {str(e)}"
                    }
            else:
                hetero_correction_details["transformation_attempt"] = {
                    "method": "Box-Cox Transformation",
                    "status": "Skipped",
                    "message": "Box-Cox transformation skipped as Y contains non-positive values."
                }

        # --- Attempt 5: Iterated Feasible Generalized Least Squares (IFGLS) if all transformations failed ---
        if not hetero_correction_details["status"] == "Success":
            ifgls_details = {
                "method": "None",
                "status": "Pending",
                "message": "",
                "iterations": 0
            }
            try:
                # --- IFGLS Implementation ---
                max_iterations = 100  # Safety limit
                tolerance = 1e-6
                
                # Start with the last known good model
                current_model = model_current_for_hetero_correction
                
                iteration = 0
                converged = False

                while not converged and iteration < max_iterations:
                    iteration += 1
                    
                    # Store old coefficients to check for convergence
                    old_params = current_model.params.copy()

                    # Get residuals and calculate new weights
                    residuals = current_model.resid
                    log_sq_resid = np.log(residuals**2 + 1e-8)
                    variance_model = sm.OLS(log_sq_resid, X_with_const).fit()
                    g_hat = variance_model.fittedvalues
                    h_hat = np.exp(g_hat)

                    if not (h_hat > 1e-8).all():
                        raise ValueError("IFGLS failed due to non-positive estimated variance (h_hat).")

                    weights = 1. / h_hat
                    
                    # Re-estimate with new weights
                    current_model = sm.WLS(y_current_for_hetero_correction, X_with_const, weights=weights).fit()
                    
                    # Check for convergence
                    new_params = current_model.params
                    param_change = np.sum((new_params - old_params)**2)
                    
                    if param_change < tolerance:
                        converged = True
                
                # --- End of IFGLS loop ---
                model = current_model # Set the main model to the final iterated model
                ifgls_details["iterations"] = iteration

                if converged:
                    # Check if the converged model actually fixed heteroskedasticity
                    bp_test_after_ifgls = het_breuschpagan(model.resid, model.model.exog)
                    if bp_test_after_ifgls[1] > 0.05:
                        ifgls_details["method"] = "Iterated FGLS (IFGLS)"
                        ifgls_details["status"] = "Success"
                        ifgls_details["message"] = f"Model berhasil konvergen dengan IFGLS dalam {iteration} iterasi dan menyelesaikan masalah heteroskedastisitas."
                    else:
                        ifgls_details["method"] = "Iterated FGLS (IFGLS)"
                        ifgls_details["status"] = "Warning"
                        ifgls_details["message"] = f"Model konvergen dengan IFGLS dalam {iteration} iterasi, namun heteroskedastisitas kemungkinan masih ada. Ini mengindikasikan potensi masalah spesifikasi model."
                else: # Failed to converge
                    ifgls_details["method"] = "Iterated FGLS (IFGLS)"
                    ifgls_details["status"] = "Warning"
                    ifgls_details["message"] = f"IFGLS gagal konvergen setelah {max_iterations} iterasi. Model dari iterasi terakhir digunakan, namun hasilnya mungkin tidak stabil."

            except Exception as e:
                model = model_current_for_hetero_correction
                ifgls_details["method"] = "Iterated FGLS (IFGLS)"
                ifgls_details["status"] = "Failed"
                ifgls_details["message"] = f"Estimasi IFGLS gagal karena error: {str(e)}. Model tidak dikoreksi."
                ifgls_details["iterations"] = iteration
            
            hetero_correction_details["wls_attempt"] = ifgls_details
            hetero_correction_details["method_used"] = ifgls_details["method"]
            hetero_correction_details["status"] = ifgls_details["status"]
            hetero_correction_details["message"] = ifgls_details["message"]

        results['heteroscedasticity_correction'] = hetero_correction_details

        # Re-run heteroscedasticity test on the final corrected model's residuals
        corrected_residuals = model.resid
        bp_test_after_correction = het_breuschpagan(corrected_residuals, model.model.exog)
        is_homoscedastic_after_correction = bool(bp_test_after_correction[1] > 0.05)
        results['heteroscedasticity_test_after_correction'] = {
            'lm_statistic': float(bp_test_after_correction[0]),
            'lm_p_value': float(bp_test_after_correction[1]),
            'f_statistic': float(bp_test_after_correction[2]),
            'f_p_value': float(bp_test_after_correction[3]),
            'is_homoscedastic': is_homoscedastic_after_correction
        }

    # --- Multicollinearity Test and Correction ---
    multicollinearity_results = {}
    if len(x_cols) > 1:
        vif_threshold = 10.0
        
        # --- Utility function to calculate VIF ---
        def get_vif_table(X_data):
            vif_df = pd.DataFrame()
            vif_df["feature"] = X_data.columns
            # Ensure X_data is a DataFrame for VIF calculation
            vif_df["VIF"] = [variance_inflation_factor(X_data.values, i) for i in range(X_data.shape[1])]
            return vif_df

        # --- Initial VIF Check ---
        X_multicol_check = sm.add_constant(X[x_cols], has_constant='add')
        vif_table_before = get_vif_table(X_multicol_check)
        multicollinearity_results['vif_table_before'] = json.loads(vif_table_before.to_json(orient='records'))
        
        vif_features = vif_table_before.query("feature != 'const'")
        max_vif_initial = vif_features['VIF'].max() if not vif_features.empty else 0

        if max_vif_initial > vif_threshold:
            multicollinearity_results['has_multicollinearity_initial'] = True
            multicollinearity_results['correction_attempts'] = []
            
            X_current = X.copy()
            x_cols_current = x_cols.copy()
            correction_successful = False

            # --- Grouped Transformation Attempts ---
            transformations = ['Log', 'Square Root', 'Reciprocal', 'Box-Cox', 'Inverse Quadratic', 'Polynomial Root']
            
            for method in transformations:
                X_temp = X_current.copy()
                x_cols_temp = x_cols_current.copy()
                
                # Identify all problematic variables for this attempt
                X_const_current = sm.add_constant(X_current[x_cols_current], has_constant='add')
                vif_table_current = get_vif_table(X_const_current)
                problematic_vars = vif_table_current[vif_table_current['VIF'] > vif_threshold]['feature'].tolist()
                
                if 'const' in problematic_vars:
                    problematic_vars.remove('const')
                
                if not problematic_vars: # If no more problematic vars, break
                    correction_successful = True
                    break

                attempt_log = {
                    "method": f"Transformasi {method}",
                    "variables_targeted": problematic_vars,
                    "status": "Pending",
                    "message": ""
                }

                try:
                    for var in problematic_vars:
                        if method == 'Log':
                            if X_temp[var].min() <= 0: raise ValueError(f"variabel '{var}' memiliki nilai non-positif.")
                            X_temp[var] = np.log(X_temp[var])
                        elif method == 'Square Root':
                            if X_temp[var].min() < 0: raise ValueError(f"variabel '{var}' memiliki nilai negatif.")
                            X_temp[var] = np.sqrt(X_temp[var])
                        elif method == 'Reciprocal':
                            if (X_temp[var] == 0).any(): raise ValueError(f"variabel '{var}' memiliki nilai nol.")
                            X_temp[var] = 1 / X_temp[var]
                        elif method == 'Box-Cox':
                            if X_temp[var].min() <= 0: raise ValueError(f"variabel '{var}' memiliki nilai non-positif.")
                            X_temp[var], _ = stats.boxcox(X_temp[var])
                        elif method == 'Inverse Quadratic':
                            if (X_temp[var] == 0).any(): raise ValueError(f"variabel '{var}' memiliki nilai nol.")
                            X_temp[var] = 1 / (X_temp[var]**2)
                        elif method == 'Polynomial Root':
                             X_temp[var] = X_temp[var]**2

                    # Check VIF after applying the transformation to all problematic vars
                    X_const_after = sm.add_constant(X_temp[x_cols_temp], has_constant='add')
                    vif_after = get_vif_table(X_const_after)
                    max_vif_after = vif_after.query("feature != 'const'")['VIF'].max()

                    if max_vif_after < vif_threshold:
                        correction_successful = True
                        X_current = X_temp
                        x_cols_current = x_cols_temp
                        attempt_log['status'] = "Berhasil"
                        attempt_log['message'] = f"Transformasi {method} berhasil menurunkan semua nilai VIF di bawah {vif_threshold}."
                        multicollinearity_results['correction_attempts'].append(attempt_log)
                        break # Exit transformation loop
                    else:
                        raise ValueError(f"VIF maksimum masih {max_vif_after:.2f}, di atas ambang batas.")

                except Exception as e:
                    attempt_log['status'] = "Gagal"
                    attempt_log['message'] = f"Gagal menerapkan transformasi {method} pada semua variabel target karena: {e}"
                    multicollinearity_results['correction_attempts'].append(attempt_log)

            # --- Iterative Variable Removal if transformations fail ---
            if not correction_successful:
                removal_log = {
                    "method": "Penghapusan Variabel Otomatis",
                    "variables_removed": [],
                    "status": "Pending",
                    "message": "Transformasi gagal, memulai penghapusan variabel dengan VIF tertinggi secara iteratif."
                }
                multicollinearity_results['correction_attempts'].append(removal_log)

                for i in range(len(x_cols)): # Max iterations = number of variables
                    if not x_cols_current:
                        break
                    X_const_current = sm.add_constant(X_current[x_cols_current], has_constant='add')
                    vif_table = get_vif_table(X_const_current)
                    if vif_table.empty:
                        break
                    max_vif_row = vif_table.query("feature != 'const'").sort_values('VIF', ascending=False).iloc[0]

                    if max_vif_row['VIF'] < vif_threshold:
                        correction_successful = True
                        removal_log['status'] = "Berhasil"
                        removal_log['message'] = "Berhasil menurunkan VIF di bawah ambang batas melalui penghapusan variabel."
                        break
                    
                    var_to_remove = max_vif_row['feature']
                    x_cols_current.remove(var_to_remove)
                    X_current.drop(columns=[var_to_remove], inplace=True)
                    removal_log['variables_removed'].append(var_to_remove)
                
                if not correction_successful:
                    removal_log['status'] = "Gagal"
                    removal_log['message'] = "Gagal menurunkan VIF di bawah ambang batas bahkan setelah beberapa penghapusan variabel."

            # --- Final Summary ---
            if correction_successful:
                multicollinearity_results['final_correction_summary'] = {
                    "status": "Berhasil",
                    "message": "Multikolinearitas berhasil ditangani."
                }
                X = X_current
                x_cols = x_cols_current
                X_with_const = sm.add_constant(X[x_cols], has_constant='add')
                model = sm.OLS(y_for_assumptions, X_with_const).fit()
            else:
                multicollinearity_results['final_correction_summary'] = {
                    "status": "Gagal",
                    "message": "Tidak dapat mengatasi multikolinearitas. Model mungkin tidak stabil. Pertimbangkan untuk meninjau kembali variabel yang digunakan."
                }
                # Revert to original model before correction attempts
                X_with_const = sm.add_constant(df_cleaned[x_cols], has_constant='add')
                model = sm.OLS(y_for_assumptions, X_with_const).fit()

            # Final VIF table
            if x_cols:
                X_const_final = sm.add_constant(X[x_cols], has_constant='add')
                vif_table_final = get_vif_table(X_const_final)
                multicollinearity_results['vif_table_final'] = json.loads(vif_table_final.to_json(orient='records'))
            else:
                multicollinearity_results['vif_table_final'] = []
        else:
            # No multicollinearity detected initially
            multicollinearity_results['has_multicollinearity_initial'] = False
            multicollinearity_results['vif_table_final'] = multicollinearity_results['vif_table_before']

    results['multicollinearity'] = multicollinearity_results

    # --- Final Model Evaluation ---
    final_residuals = model.resid
    y_pred = model.predict(X_with_const)
    
    results['model_summary'] = {
        'r_squared': float(model.rsquared), 'adj_r_squared': float(model.rsquared_adj),
        'f_statistic': float(model.fvalue), 'f_p_value': float(model.f_pvalue)
    }
    
    t_test_table = model.summary2().tables[1]
    t_test_table.reset_index(inplace=True)
    t_test_table.rename(columns={'index': 'Variable'}, inplace=True)
    results['t_test'] = json.loads(t_test_table.to_json(orient='records'))

    results['f_test_summary'] = {
        'df_model': int(model.df_model), 'df_residuals': int(model.df_resid),
        'f_statistic': float(model.fvalue), 'p_value': float(model.f_pvalue),
        'is_significant': bool(model.f_pvalue < 0.05)
    }
    
    params = model.params
    model_type = "Ordinary Least Squares (OLS)"
    if results.get('heteroscedasticity_correction'):
        method = results['heteroscedasticity_correction'].get('method_used')
        if method == 'Weighted Least Squares (WLS)':
            model_type = 'Weighted Least Squares (WLS)'
        elif method == 'Robust Standard Errors (HCSE)':
            model_type = 'OLS with Robust Standard Errors (HCSE)'
    if multicollinearity_results.get('correction') and multicollinearity_results['correction']['status'] == 'Success':
        model_type = "OLS with Variable Removed"

    results['predicted_values'] = y_pred.tolist()
    results['residuals_final'] = final_residuals.tolist()

    # Autocorrelation Test on final residuals
    dw_statistic = None
    is_autocorrelated = False
    autocorrelation_message = ""

    if len(final_residuals) > 1: # Durbin-Watson requires at least 2 observations
        try:
            dw_statistic = durbin_watson(final_residuals)
            is_autocorrelated = not (1.5 <= dw_statistic <= 2.5)
        except Exception as e:
            autocorrelation_message = f"Gagal menghitung statistik Durbin-Watson: {str(e)}"
    else:
        autocorrelation_message = "Tidak cukup observasi untuk menghitung statistik Durbin-Watson (minimal 2 observasi diperlukan)."

    results['autocorrelation_test'] = {
        'statistic': float(dw_statistic) if dw_statistic is not None else None,
        'is_autocorrelated': is_autocorrelated,
        'message': autocorrelation_message
    }

    # --- 6a. Automatic Autocorrelation Correction ---
    if is_autocorrelated and len(final_residuals) > 2: # Need enough data for correction
        correction_details = {
            "method_used": "None",
            "status": "Pending",
            "message": ""
        }
        try:
            # Use Generalized Least Squares with autoregressive error term of order 1 (AR(1))
            glsar_model = sm.GLSAR(y_for_assumptions, X_with_const, rho=1)
            glsar_results = glsar_model.fit()
            
            # Check DW on the new residuals
            dw_after_correction = durbin_watson(glsar_results.resid)
            is_autocorrelated_after = not (1.5 <= dw_after_correction <= 2.5)

            correction_details['method_used'] = "Generalized Least Squares (GLSAR with AR(1))"
            if not is_autocorrelated_after:
                correction_details['status'] = "Success"
                correction_details['message'] = "Model berhasil dikoreksi menggunakan GLSAR, dan masalah autokorelasi teratasi."
                # IMPORTANT: Update the main model to the corrected one
                model = glsar_results
            else:
                correction_details['status'] = "Warning"
                correction_details['message'] = "Koreksi GLSAR diterapkan, namun statistik Durbin-Watson masih berada di luar rentang aman. Masalah mungkin masih ada."

            results['autocorrelation_correction'] = correction_details
            results['autocorrelation_test_after_correction'] = {
                'statistic': float(dw_after_correction),
                'is_autocorrelated': is_autocorrelated_after
            }

        except Exception as e:
            results['autocorrelation_correction'] = {
                "method_used": "GLSAR",
                "status": "Failed",
                "message": f"Koreksi autokorelasi gagal karena error: {str(e)}"
            }

    # --- Regression Model Equation ---
    y_name = y_col
    if results.get('normality_transformation') and results['normality_transformation']['transformation_applied'] != "None":
        y_name = results['normality_transformation']['transformation_applied']
    
    if model_type == 'Kuadrat Terkecil Tertimbang (WLS)':
        y_name = f"WLS-ditransformasi {y_name}"

    model_equation = f"{y_name} = {params.get('const', 0):.4f}"
    for col in x_cols:
        coeff = params.get(col, 0)
        model_equation += f" + {coeff:.4f}*{col}" if coeff >= 0 else f" - {abs(coeff):.4f}*{col}"
        
    results['regression_model'] = {
        'equation': str(model_equation),
        'coefficients': {k: float(v) for k, v in params.to_dict().items()},
        'model_type': model_type
    }

    return json.loads(json.dumps(results, cls=NpEncoder))