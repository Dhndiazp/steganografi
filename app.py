import streamlit as st
from PIL import Image
import numpy as np
from io import BytesIO

st.set_page_config(page_title="Steganografi Teks", layout="wide")

st.title("Aplikasi Steganografi Teks (LSB) — Streamlit")
st.markdown("Masukkan citra & teks yang ingin disembunyikan. Aplikasi ini menggunakan Least Significant Bit (LSB) pada kanal RGB.")

# ----------------- Utilities -----------------

def _text_to_bits(text: str) -> str:
    return ''.join(f"{b:08b}" for b in text.encode('utf-8'))


def _int_to_32bits(n: int) -> str:
    return f"{n:032b}"


def _bits_to_int(bstr: str) -> int:
    return int(bstr, 2)


def _bits_to_text(bstr: str) -> str:
    # group by 8
    bytes_ = [bstr[i:i+8] for i in range(0, len(bstr), 8)]
    return bytes(bytearray(int(b, 2) for b in bytes_)).decode('utf-8', errors='replace')


def embed_text_in_image(img: Image.Image, message: str) -> Image.Image:
    """Embed message into image using 1 LSB per color channel (RGB)."""
    img = img.convert('RGB')
    arr = np.array(img)
    h, w, _ = arr.shape
    num_pixels = h * w
    # prepare bits: 32-bit length prefix (bytes length) + message bits
    message_bytes = message.encode('utf-8')
    length = len(message_bytes)
    header = _int_to_32bits(length)
    message_bits = _text_to_bits(message)
    bits = header + message_bits
    capacity = num_pixels * 3  # 3 channels, 1 bit each
    if len(bits) > capacity:
        raise ValueError(f"Pesan terlalu panjang untuk citra ini. Kapasitas: {capacity} bit, diperlukan: {len(bits)} bit")

    flat = arr.flatten()
    # modify LSB of first len(bits) values
    for i, bit in enumerate(bits):
        flat[i] = (flat[i] & 0b11111110) | int(bit)
    new_arr = flat.reshape(arr.shape)
    return Image.fromarray(new_arr.astype('uint8'))


def extract_text_from_image(img: Image.Image) -> str:
    img = img.convert('RGB')
    arr = np.array(img)
    flat = arr.flatten()
    # read 32 bits header
    header_bits = ''.join(str(flat[i] & 1) for i in range(32))
    length = _bits_to_int(header_bits)
    total_bits = length * 8
    bits = ''.join(str(flat[32 + i] & 1) for i in range(total_bits))
    return _bits_to_text(bits)


def pil_image_to_bytes(img: Image.Image, fmt='PNG') -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()

# ----------------- UI -----------------

col1, col2 = st.columns([1, 1])

with col1:
    uploaded = st.file_uploader("Unggah citra (PNG/JPG)", type=["png", "jpg", "jpeg"], accept_multiple_files=False)
    input_text = st.text_area("Teks yang akan disembunyikan", height=150)
    embed_btn = st.button("Sisipkan teks ke citra")

with col2:
    st.markdown("**Hasil & Ekstraksi**")
    uploaded_stego = st.file_uploader("(Opsional) Unggah citra stego untuk ekstraksi", type=["png", "jpg", "jpeg"], accept_multiple_files=False, key='stego')
    extract_btn = st.button("Ekstrak teks dari citra (unggah citra stego atau gunakan hasil di kiri)")

# Display original image and stego after embedding
if uploaded:
    try:
        original = Image.open(uploaded).convert('RGB')
        st.sidebar.image(original, caption='Citra Asli', use_column_width=True)
    except Exception as e:
        st.error(f"Gagal membuka citra: {e}")
        original = None
else:
    original = None

st.write('---')

if embed_btn:
    if original is None:
        st.error('Silakan unggah citra terlebih dahulu di kiri.')
    elif not input_text:
        st.error('Teks kosong. Masukkan teks yang akan disembunyikan.')
    else:
        try:
            stego = embed_text_in_image(original, input_text)
            st.success('Teks berhasil disisipkan ke citra.')
            c1, c2 = st.columns(2)
            with c1:
                st.image(original, caption='Citra Asli', use_column_width=True)
            with c2:
                st.image(stego, caption='Citra Stego', use_column_width=True)

            # download buttons
            stego_bytes = pil_image_to_bytes(stego, fmt='PNG')
            st.download_button('Download citra stego (PNG)', stego_bytes, file_name='stego.png', mime='image/png')
            st.download_button('Download teks yang disisipkan (.txt)', input_text.encode('utf-8'), file_name='hidden_text.txt', mime='text/plain')

            # show extracted text as verification
            extracted = extract_text_from_image(stego)
            st.text_area('Teks (hasil ekstraksi — verifikasi)', value=extracted, height=150)

        except Exception as e:
            st.error(f"Gagal menyisipkan teks: {e}")

# Extraction from uploaded stego or last result
if extract_btn:
    target_img = None
    if uploaded_stego:
        try:
            target_img = Image.open(uploaded_stego).convert('RGB')
        except Exception as e:
            st.error(f"Gagal membuka citra stego: {e}")
            target_img = None
    elif 'stego' in globals() and st.session_state.get('stego') is None:
        # fallback: if user used the embed flow above, variable `stego` exists in this run
        try:
            target_img = stego
        except NameError:
            target_img = None

    if target_img is None:
        st.error('Tidak ada citra stego untuk diekstrak. Unggah citra stego di kanan atau lakukan proses penyisipan terlebih dahulu.')
    else:
        try:
            extracted = extract_text_from_image(target_img)
            st.success('Teks berhasil diekstrak.')
            st.text_area('Teks hasil ekstraksi', value=extracted, height=200)
            st.download_button('Download teks ekstrak (.txt)', extracted.encode('utf-8'), file_name='extracted_text.txt', mime='text/plain')
        except Exception as e:
            st.error(f"Gagal mengekstrak teks: {e}")

st.markdown('---')
st.markdown('**Catatan teknis:** Aplikasi ini menggunakan 1 bit per kanal warna (RGB) — total 3 bit/pixel. Pesan diawali header 32-bit yang menyimpan panjang pesan (dalam byte).')

st.markdown('**Saran:** Gunakan citra beresolusi cukup besar untuk menyisipkan teks panjang; jangan gunakan citra yang sudah terkompresi berat (lossy) jika ingin hasil yang andal.')
