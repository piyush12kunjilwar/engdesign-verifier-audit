# Sources

Each Tier 2 check and each engineering rule in the hardened verifier cites one entry here. Local
copies were downloaded on 2026-12-08 into `sources/` (not committed: two are copyrighted). The
SHA-256 identifies the exact copy read. Quotes are verbatim from the text extracted from that copy.

## S1. Astrom and Murray, Feedback Systems, 2nd edition

- Electronic edition v3.1.5 (2020-07-24), Princeton University Press, from https://fbsbook.org
  (PDF link on that page: http://www.cds.caltech.edu/~murray/books/AM08/pdf/fbs-public_24Jul2020.pdf).
- File `fbs-public_24Jul2020.pdf`, SHA-256 `e2fa6992fe5a4773e0e8857b90a4d7d1aa10af0a48fb3b8d45e6f7c1d8bad7ec`.
- S1a, section 6.3, p. 6-21 (settling-time definition, used by the 2% band and the 5% sensitivity check):
  "the settling time Ts is the amount of time required for the signal to stay within 2% of its
  final value for all future times. The settling time is also sometimes defined as reaching 1%
  or 5% of the final value"
- S1b, section 11.5, p. 11-19 (derivative filter, XG_13 Tier 2):
  "The effect of measurement noise may be reduced by replacing the term kds by kds/(1 + sTf) ...
  The time constant of the filter is typically chosen as Tf = (kd/kp)/N = Td/N, with N in the
  range 5-20."
- S1c, section 10.3, p. 10-17 (robustness, XG_13 Tier 2):
  "Reasonable values of the margins are phase margin 30-60 degrees, gain margin gm = 2-5, and
  stability margin sm = 0.5-0.8." Same section: "the peak magnitude Ms of the closed loop
  transfer function 1/(1 + P(s)C(s)) is related to the stability margin through the formula
  sm = 1/Ms". So sm >= 0.5 means Ms <= 2.
- S1d, section 13.2, p. 13-11 (context for S1c): "Reasonable values of Mt are in the range of 1.2
  to 2."

## S2. J. O. Smith III, Introduction to Digital Filters with Audio Applications (CCRMA, Stanford)

- Page "Stability Revisited", https://ccrma.stanford.edu/~jos/filters/Stability_Revisited.html
- File `jos_stability_revisited.html`, SHA-256 `4a390387c7f689b20de3d9f629a5e7625fe2e3570bd792e02c810a30b57cd667`.
- Quote (AV_02 Tier 2, IIR stability): "an irreducible filter transfer function is stable if and
  only if all its poles are inside the unit circle in the z plane ... if there is an observable
  (non-canceled) pole outside the unit circle, then there is an exponentially increasing
  component of the impulse response."

## S3. J. O. Smith III, Spectral Audio Signal Processing (CCRMA, Stanford)

- Page "Downsampling and Aliasing", https://ccrma.stanford.edu/~jos/sasp/Downsampling_Aliasing.html
- File `jos_downsampling_aliasing.html`, SHA-256 `6835d414ff4948c8c4bfaaf3cec04a744e3126da3d33ceacdbd54e6785e16986`.
- Quote (AV_03 aliasing bands): "The aliasing theorem states that downsampling in time corresponds
  to aliasing in the frequency domain ... in order to downsample by factor M without aliasing, we
  must first lowpass-filter the spectrum to (-pi/M, pi/M)."
- Companion page "Downsampling Theorem (Aliasing Theorem)",
  https://ccrma.stanford.edu/~jos/mdft/Downsampling_Theorem_Aliasing_Theorem.html, file
  `jos_downsampling_theorem.html`, SHA-256 `9cba9d887c13bde4d279cf8c3e8a2509b7d5afc4674a69ad0f940e67f627121c`.
- Use: with fs_in = 48 kHz and M = 6 (fs_out = 8 kHz), a component at f lands at |f - 8000k|.
  It lands inside the 0 to 3.5 kHz useful band for f in 4.5-11.5, 12.5-19.5 and 20.5-24 kHz.

## S4. Panasonic NCR18650B lithium-ion cell datasheet

- Copy hosted at https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/Panasonic-NCR18650B-datasheet.pdf
  (not Panasonic's own site; the sheet carries "VERSION 13.11 R1", no date).
- File `ncr18650b_datasheet.pdf`, SHA-256 `6d0ad29af7b99f1f4a692233c71b7057ac7644c857e335077d8b6b7fc8bd6a03`.
- Values: "Capacity Min. 3250mAh, Typ. 3350mAh", "Nominal voltage 3.6V", "Weight (max.) 48.5 g",
  "Energy density ... Gravimetric: 243 Wh/kg" with footnote "(3) Energy density based on bare cell
  dimensions".
- Use: an upper bound on cell-level specific energy for a commercial high-energy 18650 cell. A pack
  is heavier than its cells, so a battery claiming more than 243 Wh/kg at pack level is beyond this
  cell. (ZH_03, only if that task's checker and prompt make battery mass a design output; to be
  settled after the static audit.)

## S5. Sutton and Graves, NASA TR R-376 (1971)

- K. Sutton and R. A. Graves Jr., "A General Stagnation-Point Convective-Heating Equation for
  Arbitrary Gas Mixtures", NASA TR R-376, November 1971. NTRS 19720003329,
  https://ntrs.nasa.gov/citations/19720003329
- File `nasa_tr_r376.pdf`, SHA-256 `bdc8c4241db8a665623a0c5466a55d7bbf738208f5c634543a8ef851a7718479`.
- Status: the scanned text extracts poorly. I have confirmed the title, summary and that K is
  tabulated in kg/(s m^(3/2) atm^(1/2)). I have NOT yet confirmed from this copy the SI constant
  1.7415e-4 that ZH_02's checker uses; that constant is not used as a fake-pass criterion unless
  it is confirmed.
