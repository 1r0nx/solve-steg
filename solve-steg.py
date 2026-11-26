#!/usr/bin/env python3

import argparse
import os
import sys
import numpy as np
from PIL import Image

def as_rgba(img):
    """Return the image as an (H, W, 4) float array in 0..1, whatever its mode.

    Grayscale ('L'), palette ('P'), 'RGB' and 'RGBA' inputs are all handled by
    letting Pillow expand to RGBA first, so callers never have to guess the
    channel count.
    """
    return np.array(img.convert("RGBA")) / 255.0

def save_image(arr, path, description=""):
    """Save a float array (0..1) as PNG and print info"""
    arr_uint8 = (arr * 255).astype(np.uint8)
    img = Image.fromarray(arr_uint8)
    img.save(path)
    h, w = arr.shape[:2]
    print(f"    [+] Saved {description} -> {path} ({w}x{h})")

def extract_bitplanes(img, outdir):
    print("[*] Extracting 8 bitplanes per channel (R,G,B,A)\n")
    arr = as_rgba(img)
    channels = ['R', 'G', 'B', 'A']
    for i, c in enumerate(channels):
        channel = arr[:, :, i]
        for bit in range(8):
            plane = np.floor(channel * 255 / (1 << bit)) % 2
            save_image(plane, os.path.join(outdir, f"{c}_bit{bit}.png"), f"{c} bitplane {bit}")
    print("\n")

def save_full_channels(img, outdir):
    print("[*] Generating full channels (Full Red, Green, Blue, Alpha)\n")
    arr = (as_rgba(img) * 255).astype(np.uint8)
    channels = ['R','G','B','A']
    for i, c in enumerate(channels):
        plane = np.zeros_like(arr)
        plane[:,:,i] = arr[:,:,i]
        plane[:,:,3] = arr[:,:,3]  # keep alpha
        save_image(plane/255.0, os.path.join(outdir,f"full_{c}.png"), f"Full {c}")
    print("\n")

def save_inverted(img, outdir):
    print("[*] Generating inverted image\n")
    arr = 1.0 - as_rgba(img)
    save_image(arr, os.path.join(outdir,"inverted.png"), "Inverted Image")
    print("\n")

def save_LSB(img, outdir):
    print("[*] Extracting LSB of R,G,B channels\n")
    arr = as_rgba(img)
    channels = ['R','G','B']
    for i, c in enumerate(channels):
        channel = arr[:,:,i]
        lsb = np.floor(channel*255) % 2
        save_image(lsb, os.path.join(outdir,f"{c}_LSB.png"), f"{c} LSB")
    print("\n")

def save_XOR(img, outdir):
    print("[*] Generating XOR between channels (R⊕G, R⊕B, G⊕B)\n")
    arr = as_rgba(img)
    R = (np.floor(arr[:,:,0]*255) % 2).astype(np.uint8)
    G = (np.floor(arr[:,:,1]*255) % 2).astype(np.uint8)
    B = (np.floor(arr[:,:,2]*255) % 2).astype(np.uint8)
    save_image(R ^ G, os.path.join(outdir,"xor_R_G.png"), "XOR R⊕G")
    save_image(R ^ B, os.path.join(outdir,"xor_R_B.png"), "XOR R⊕B")
    save_image(G ^ B, os.path.join(outdir,"xor_G_B.png"), "XOR G⊕B")
    print("\n")
    
def save_alpha_inverted(img, outdir):
    print("[*] Generating inverted alpha bitplanes\n")
    arr = as_rgba(img)
    alpha = arr[:,:,3]
    for bit in range(8):
        plane = 1 - (np.floor(alpha*255/(1<<bit)) %2)
        save_image(plane, os.path.join(outdir,f"alpha_bit{bit}_inv.png"), f"Alpha bit {bit} inverted")
    print("\n")

def main():
    parser = argparse.ArgumentParser(
        description="StegSolve-like Python tool: generate bitplanes, full channels, LSB, XOR, inversions etc. in a directory",
        epilog="Example:\n  python3 solve-steg.py image.png -o output_dir"
    )
    parser.add_argument("image", help="Path to the input image (PNG, JPG, etc.)")
    parser.add_argument("-o","--outdir", default="_planes", help="Directory where generated images will be saved")
    parser.add_argument("-f","--force", action="store_true", help="Reuse the output directory if it already exists")
            
    args = parser.parse_args()

    # Load the image before touching the filesystem: a bad path must not leave
    # an empty output directory behind.
    try:
        img = Image.open(args.image).convert("RGBA")
    except (OSError, ValueError) as e:
        print(f"[!] cannot open image '{args.image}': {e}", file=sys.stderr)
        sys.exit(1)
    w, h = img.size
    print(f"[*] Loaded image: {args.image} ({w}x{h})\n")

    if os.path.exists(args.outdir) and not args.force:
        print(f"[!] Output directory '{args.outdir}' already exists (use -f/--force to overwrite).",
              file=sys.stderr)
        sys.exit(1)
    os.makedirs(args.outdir, exist_ok=True)
    print(f"[*] Output directory '{args.outdir}'")

    extract_bitplanes(img, args.outdir)
    save_full_channels(img, args.outdir)
    save_inverted(img, args.outdir)
    save_LSB(img, args.outdir)
    save_XOR(img, args.outdir)
    save_alpha_inverted(img, args.outdir)

    print(f"[*] All done! Generated images are in '{args.outdir}'")

if __name__ == "__main__":
    main()