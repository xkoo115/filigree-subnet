use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyReadonlyArray3};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use sha2::{Digest, Sha256};

fn psnr_inner(a: &PyReadonlyArray3<u8>, b: &PyReadonlyArray3<u8>) -> PyResult<f64> {
    let a = a.as_array();
    let b = b.as_array();
    if a.shape() != b.shape() {
        return Err(PyValueError::new_err(format!(
            "Shape mismatch: {:?} vs {:?}",
            a.shape(),
            b.shape()
        )));
    }
    let n = a.len();
    if n == 0 {
        return Err(PyValueError::new_err("Empty image"));
    }

    let mut sum_sq: u64 = 0;
    if let (Some(sa), Some(sb)) = (a.as_slice(), b.as_slice()) {
        for (&va, &vb) in sa.iter().zip(sb.iter()) {
            let d = va as i32 - vb as i32;
            sum_sq += (d * d) as u64;
        }
    } else {
        for (&va, &vb) in a.iter().zip(b.iter()) {
            let d = va as i32 - vb as i32;
            sum_sq += (d * d) as u64;
        }
    }

    if sum_sq == 0 {
        return Ok(100.0);
    }
    let mse = (sum_sq as f64) / (n as f64);
    let psnr = 10.0 * ((255.0_f64 * 255.0_f64) / mse).log10();
    Ok(psnr.min(100.0))
}

/// Compute deterministic PSNR between two uint8 RGB images of shape (H, W, 3).
/// Returns 100.0 when images are bit-identical (MSE == 0).
#[pyfunction]
fn psnr_u8(a: PyReadonlyArray3<u8>, b: PyReadonlyArray3<u8>) -> PyResult<f64> {
    psnr_inner(&a, &b)
}

/// Build a 1D normalized Gaussian kernel of size 11 with sigma = 1.5 (Wang et al. 2004).
fn gaussian_kernel_11() -> [f64; 11] {
    let sigma = 1.5_f64;
    let mut k = [0.0_f64; 11];
    let mut sum = 0.0_f64;
    for i in 0..11 {
        let x = (i as f64) - 5.0;
        let v = (-x * x / (2.0 * sigma * sigma)).exp();
        k[i] = v;
        sum += v;
    }
    for v in &mut k {
        *v /= sum;
    }
    k
}

/// Separable valid-region 2D Gaussian convolution (output size (h-10) x (w-10)).
fn gaussian_blur_valid(src: &[f64], h: usize, w: usize, k: &[f64; 11]) -> Vec<f64> {
    let out_w = w - 10;
    let out_h = h - 10;
    // Horizontal pass: h x out_w
    let mut tmp = vec![0.0_f64; h * out_w];
    for y in 0..h {
        let row = &src[y * w..(y + 1) * w];
        let dst_row = &mut tmp[y * out_w..(y + 1) * out_w];
        for x in 0..out_w {
            let mut acc = 0.0_f64;
            for t in 0..11 {
                acc += row[x + t] * k[t];
            }
            dst_row[x] = acc;
        }
    }
    // Vertical pass: out_h x out_w
    let mut out = vec![0.0_f64; out_h * out_w];
    for y in 0..out_h {
        let dst_row = &mut out[y * out_w..(y + 1) * out_w];
        for t in 0..11 {
            let weight = k[t];
            let src_row = &tmp[(y + t) * out_w..(y + t + 1) * out_w];
            for x in 0..out_w {
                dst_row[x] += src_row[x] * weight;
            }
        }
    }
    out
}

fn ssim_inner(a: &PyReadonlyArray3<u8>, b: &PyReadonlyArray3<u8>) -> PyResult<f64> {
    let a = a.as_array();
    let b = b.as_array();
    if a.shape() != b.shape() {
        return Err(PyValueError::new_err(format!(
            "Shape mismatch: {:?} vs {:?}",
            a.shape(),
            b.shape()
        )));
    }
    let shape = a.shape();
    let (h, w, c) = (shape[0], shape[1], shape[2]);
    if c != 3 {
        return Err(PyValueError::new_err("Expected RGB image with 3 channels"));
    }
    if h < 11 || w < 11 {
        return Err(PyValueError::new_err(
            "Image dimensions must be at least 11x11 for SSIM",
        ));
    }

    let n = h * w;
    let mut xa = vec![0.0_f64; n];
    let mut xb = vec![0.0_f64; n];

    if let (Some(sa), Some(sb)) = (a.as_slice(), b.as_slice()) {
        for i in 0..n {
            let j = i * 3;
            xa[i] = 0.299 * (sa[j] as f64)
                + 0.587 * (sa[j + 1] as f64)
                + 0.114 * (sa[j + 2] as f64);
            xb[i] = 0.299 * (sb[j] as f64)
                + 0.587 * (sb[j + 1] as f64)
                + 0.114 * (sb[j + 2] as f64);
        }
    } else {
        for y in 0..h {
            for x in 0..w {
                let idx = y * w + x;
                xa[idx] = 0.299 * (a[[y, x, 0]] as f64)
                    + 0.587 * (a[[y, x, 1]] as f64)
                    + 0.114 * (a[[y, x, 2]] as f64);
                xb[idx] = 0.299 * (b[[y, x, 0]] as f64)
                    + 0.587 * (b[[y, x, 1]] as f64)
                    + 0.114 * (b[[y, x, 2]] as f64);
            }
        }
    }

    let mut xa2 = vec![0.0_f64; n];
    let mut xb2 = vec![0.0_f64; n];
    let mut xab = vec![0.0_f64; n];
    for i in 0..n {
        xa2[i] = xa[i] * xa[i];
        xb2[i] = xb[i] * xb[i];
        xab[i] = xa[i] * xb[i];
    }

    let k = gaussian_kernel_11();
    let mu_a = gaussian_blur_valid(&xa, h, w, &k);
    let mu_b = gaussian_blur_valid(&xb, h, w, &k);
    let mu_a2 = gaussian_blur_valid(&xa2, h, w, &k);
    let mu_b2 = gaussian_blur_valid(&xb2, h, w, &k);
    let mu_ab = gaussian_blur_valid(&xab, h, w, &k);

    let c1 = (0.01_f64 * 255.0_f64).powi(2);
    let c2 = (0.03_f64 * 255.0_f64).powi(2);

    let m = mu_a.len();
    let mut ssim_sum = 0.0_f64;
    for i in 0..m {
        let ma = mu_a[i];
        let mb = mu_b[i];
        let ma2 = ma * ma;
        let mb2 = mb * mb;
        let mab = ma * mb;
        let sig_a2 = (mu_a2[i] - ma2).max(0.0);
        let sig_b2 = (mu_b2[i] - mb2).max(0.0);
        let sig_ab = mu_ab[i] - mab;
        let num = (2.0 * mab + c1) * (2.0 * sig_ab + c2);
        let den = (ma2 + mb2 + c1) * (sig_a2 + sig_b2 + c2);
        ssim_sum += num / den;
    }

    Ok(ssim_sum / (m as f64))
}

/// Compute deterministic Wang (2004) SSIM on BT.601 luma with 11x11 Gaussian window (sigma=1.5),
/// K1=0.01, K2=0.03, data_range=255.0, mean over the valid interior region.
#[pyfunction]
fn ssim_u8(a: PyReadonlyArray3<u8>, b: PyReadonlyArray3<u8>) -> PyResult<f64> {
    ssim_inner(&a, &b)
}

fn hamming_inner(a: &PyReadonlyArray1<u8>, b: &PyReadonlyArray1<u8>) -> PyResult<usize> {
    let a = a.as_array();
    let b = b.as_array();
    if a.len() != b.len() {
        return Err(PyValueError::new_err(format!(
            "Bit length mismatch: {} vs {}",
            a.len(),
            b.len()
        )));
    }
    let mut dist = 0usize;
    for (&va, &vb) in a.iter().zip(b.iter()) {
        if (va != 0) != (vb != 0) {
            dist += 1;
        }
    }
    Ok(dist)
}

/// Compute Hamming distance between two 1D uint8 bit arrays (0/1).
#[pyfunction]
fn hamming_u8(a: PyReadonlyArray1<u8>, b: PyReadonlyArray1<u8>) -> PyResult<usize> {
    hamming_inner(&a, &b)
}

/// Compute bit accuracy (fraction of matching bits) between two 1D uint8 bit arrays.
#[pyfunction]
fn bit_accuracy_u8(a: PyReadonlyArray1<u8>, b: PyReadonlyArray1<u8>) -> PyResult<f64> {
    let len = a.as_array().len();
    if len == 0 {
        return Err(PyValueError::new_err("Empty bit array"));
    }
    let dist = hamming_inner(&a, &b)?;
    Ok(1.0 - (dist as f64) / (len as f64))
}

/// Compute Bit Error Rate (1 - bit_accuracy).
#[pyfunction]
fn ber_u8(a: PyReadonlyArray1<u8>, b: PyReadonlyArray1<u8>) -> PyResult<f64> {
    Ok(1.0 - bit_accuracy_u8(a, b)?)
}

/// Compute Intersection over Union (IoU) for two 2D uint8 boolean masks (0 vs non-zero).
/// Returns 1.0 when both masks are empty.
#[pyfunction]
fn iou_mask_u8(pred: PyReadonlyArray2<u8>, truth: PyReadonlyArray2<u8>) -> PyResult<f64> {
    let p = pred.as_array();
    let t = truth.as_array();
    if p.shape() != t.shape() {
        return Err(PyValueError::new_err(format!(
            "Mask shape mismatch: {:?} vs {:?}",
            p.shape(),
            t.shape()
        )));
    }
    let mut inter: u64 = 0;
    let mut uni: u64 = 0;
    for (&vp, &vt) in p.iter().zip(t.iter()) {
        let bp = vp != 0;
        let bt = vt != 0;
        if bp && bt {
            inter += 1;
        }
        if bp || bt {
            uni += 1;
        }
    }
    if uni == 0 {
        return Ok(1.0);
    }
    Ok((inter as f64) / (uni as f64))
}

/// Compute SHA-256 hex digest of arbitrary bytes.
#[pyfunction]
fn sha256_hex(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    let digest = hasher.finalize();
    let mut out = String::with_capacity(64);
    for b in digest {
        out.push_str(&format!("{:02x}", b));
    }
    out
}

/// Compute cosine similarity between two 1D f32 vectors (used for Sybil & attack residual clustering).
#[pyfunction]
fn cosine_similarity_f32(a: PyReadonlyArray1<f32>, b: PyReadonlyArray1<f32>) -> PyResult<f64> {
    let a = a.as_array();
    let b = b.as_array();
    if a.len() != b.len() {
        return Err(PyValueError::new_err(format!(
            "Vector length mismatch: {} vs {}",
            a.len(),
            b.len()
        )));
    }
    let mut dot = 0.0_f64;
    let mut na = 0.0_f64;
    let mut nb = 0.0_f64;
    if let (Some(sa), Some(sb)) = (a.as_slice(), b.as_slice()) {
        for (&va, &vb) in sa.iter().zip(sb.iter()) {
            let fa = va as f64;
            let fb = vb as f64;
            dot += fa * fb;
            na += fa * fa;
            nb += fb * fb;
        }
    } else {
        for (&va, &vb) in a.iter().zip(b.iter()) {
            let fa = va as f64;
            let fb = vb as f64;
            dot += fa * fb;
            na += fa * fa;
            nb += fb * fb;
        }
    }
    if na == 0.0 && nb == 0.0 {
        return Ok(1.0);
    }
    if na == 0.0 || nb == 0.0 {
        return Ok(0.0);
    }
    Ok((dot / (na.sqrt() * nb.sqrt())).clamp(-1.0, 1.0))
}

/// Evaluate all deterministic metrics for a single (orig, candidate, bits_true, bits_pred) tuple in one FFI call.
#[pyfunction]
#[pyo3(signature = (orig, cand, bits_true, bits_pred, mask_pred=None, mask_true=None))]
fn eval_pair<'py>(
    py: Python<'py>,
    orig: PyReadonlyArray3<u8>,
    cand: PyReadonlyArray3<u8>,
    bits_true: PyReadonlyArray1<u8>,
    bits_pred: PyReadonlyArray1<u8>,
    mask_pred: Option<PyReadonlyArray2<u8>>,
    mask_true: Option<PyReadonlyArray2<u8>>,
) -> PyResult<Bound<'py, PyDict>> {
    let psnr = psnr_inner(&orig, &cand)?;
    let ssim = ssim_inner(&orig, &cand)?;
    let hamming = hamming_inner(&bits_true, &bits_pred)?;
    let len = bits_true.as_array().len();
    let bit_acc = if len > 0 {
        1.0 - (hamming as f64) / (len as f64)
    } else {
        0.0
    };
    let ber = 1.0 - bit_acc;
    let dict = PyDict::new(py);
    dict.set_item("psnr", psnr)?;
    dict.set_item("ssim", ssim)?;
    dict.set_item("hamming", hamming)?;
    dict.set_item("bit_accuracy", bit_acc)?;
    dict.set_item("ber", ber)?;
    if let (Some(mp), Some(mt)) = (mask_pred, mask_true) {
        dict.set_item("iou", iou_mask_u8(mp, mt)?)?;
    } else {
        dict.set_item("iou", py.None())?;
    }
    Ok(dict)
}

#[pymodule]
fn filigree_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(psnr_u8, m)?)?;
    m.add_function(wrap_pyfunction!(ssim_u8, m)?)?;
    m.add_function(wrap_pyfunction!(hamming_u8, m)?)?;
    m.add_function(wrap_pyfunction!(bit_accuracy_u8, m)?)?;
    m.add_function(wrap_pyfunction!(ber_u8, m)?)?;
    m.add_function(wrap_pyfunction!(iou_mask_u8, m)?)?;
    m.add_function(wrap_pyfunction!(sha256_hex, m)?)?;
    m.add_function(wrap_pyfunction!(cosine_similarity_f32, m)?)?;
    m.add_function(wrap_pyfunction!(eval_pair, m)?)?;
    Ok(())
}
