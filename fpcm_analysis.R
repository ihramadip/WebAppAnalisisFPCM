
# Menerima argumen dari baris perintah
args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2) {
  stop("Dibutuhkan dua argumen: path_input dan path_output", call. = FALSE)
}
input_path <- args[1]
output_path <- args[2]

# Instal paket jika belum ada (opsional, tapi membantu untuk deployment)
# Anda bisa menghapus bagian ini jika sudah yakin semua paket terinstal
# list.of.packages <- c("readxl", "writexl", "ppclust", "inaparc", "dplyr")
# new.packages <- list.of.packages[!(list.of.packages %in% installed.packages()[,"Package"])]
# if(length(new.packages)) install.packages(new.packages)

# Memuat library yang diperlukan
library(readxl)
library(writexl)
library(ppclust)
library(inaparc)
library(dplyr)

# Membaca data dari path input
tryCatch({
  # Cek ekstensi file untuk menggunakan fungsi baca yang sesuai
  if (endsWith(input_path, ".xlsx") || endsWith(input_path, ".xls")) {
    data_input <- read_excel(input_path)
  } else {
    data_input <- read.csv(input_path)
  }
}, error = function(e) {
  stop(paste("Gagal membaca file input:", e$message), call. = FALSE)
})

# Menghapus kolom pertama untuk clustering
data_for_clustering <- data_input[, -1]

# Memastikan semua data numerik
data_for_clustering <- data.frame(lapply(data_for_clustering, function(x) as.numeric(as.character(x))))

# Mengidentifikasi baris yang lengkap (tanpa NA) untuk proses clustering
complete_rows <- complete.cases(data_for_clustering)

# Filter data untuk clustering berdasarkan baris yang lengkap
data1 <- data_for_clustering[complete_rows, ]

# Filter data input asli untuk output, agar barisnya sesuai dengan data yang di-cluster
original_data_for_output <- data_input[complete_rows, ]


if (nrow(data1) < 3) {
  stop("Data tidak cukup untuk clustering setelah dibersihkan (kurang dari 3 baris).", call. = FALSE)
}


# --- Proses Clustering FPCM ---

# Bangkitkan matriks keanggotaan awal untuk 3 klaster
u3 <- inaparc::imembrand(nrow(data1), k = 3)$u

# Algoritma FCM sebagai langkah awal
fcm.res.3 <- fcm(data1, centers = 3, memberships = u3, m = 2.5, iter.max = 100, con.val = 1e-5)

# Algoritma FPCM menggunakan hasil FCM
fpcm.res.3 <- fpcm(data1, centers = fcm.res.3$v, memberships = fcm.res.3$u, m = 2.5, eta = 2, iter.max = 100, con.val = 1e-5)

# Menggabungkan data asli yang sudah difilter dengan hasil cluster
cluster_col <- fpcm.res.3$cluster
clustered_data <- cbind(original_data_for_output, cluster = cluster_col)

# Menyimpan hasil ke path output dalam format Excel
tryCatch({
  write_xlsx(clustered_data, output_path)
  # Cetak pesan sukses ke stdout agar Python bisa menangkapnya
  cat("Analisis FPCM berhasil. Hasil disimpan di:", output_path, "
")
}, error = function(e) {
  stop(paste("Gagal menyimpan file output:", e$message), call. = FALSE)
})
