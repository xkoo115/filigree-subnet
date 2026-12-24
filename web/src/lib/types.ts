export interface WaveformPoint {
  freq: number;
  watermark: number;
  attack: number;
}

export interface DuelRow {
  miner: string;
  psnr: number;
  ssim: number;
  post_attack_bit_acc: number;
  detected: boolean;
}

export interface ForensicCase {
  id: string;
  title: string;
  subtitle: string;
  license: string;
  source_url: string;
  watermarker: string;
  decoder_bundle_hash: string;
  drand_round: number;
  images: {
    original: string;
    watermarked: string;
    attacked: string;
    residual: string;
    tamper_heatmap: string | null;
  };
  payload_hex: string;
  decoded_hex: string;
  bits_true: string;
  bits_decoded: string;
  metrics: {
    psnr: number;
    ssim: number;
    lpips: number | null;
    attack_psnr: number;
    attack_ssim: number;
    clean_bit_accuracy: number;
    bit_accuracy: number;
    ber: number;
    bits_recovered: number;
    iou: number | null;
    decode_ms: number;
    detected: boolean;
  };
  attack: {
    name: string;
    params: Record<string, unknown>;
  };
  duel_comparison?: DuelRow[];
  waveform: WaveformPoint[];
  generated_by: string;
  generated_at: string;
}

export interface ArenaEpoch {
  epoch: number;
  drand_round: number;
  payload_hex: string;
  best_blue: number;
  avg_blue: number;
  best_red: number;
  blue_scores: Record<string, number>;
  red_scores: Record<string, number>;
  verifier_latency_ms: number;
  receipt_file: string;
}

export interface ArenaData {
  metrics_backend: string;
  drand_latest_round: number;
  epochs: ArenaEpoch[];
  latest_receipt: {
    epoch: number;
    network: string;
    netuid: number | null;
    crv4_enabled: boolean;
    mechanism_split: number[];
    drand: { round: number; randomness: string; signature: string; source: string };
    payload_hex: string;
    metrics_backend: string;
    verifier_latency_ms: number;
    blue_miners: Array<{
      uid: number;
      hotkey: string;
      model: string;
      decoder_bundle_hash: string;
      supports_localization: boolean;
      metrics: {
        psnr: number;
        ssim: number;
        fpr: number;
        decode_ms: number;
        clean_bit_acc: number;
        tamper_iou: number;
      };
      breakdown: {
        passed_all_gates: boolean;
        r_waves: number;
        r_adv: number;
        l_tamper: number;
        q_bonus: number;
        sybil_factor: number;
        final_score: number;
      };
    }>;
    red_miners: Array<{
      uid: number;
      hotkey: string;
      model: string;
      metrics: {
        psnr: number;
        ssim: number;
        novelty: number;
      };
      breakdown: {
        passed_all_gates: boolean;
        weighted_efficacy: number;
        stealth: number;
        novelty: number;
        final_score: number;
      };
    }>;
    weights: {
      blue: { mechid: number; uids: number[]; float: number[]; u16: number[] };
      red: { mechid: number; uids: number[]; float: number[]; u16: number[] };
    };
    on_chain: Record<string, string | null>;
  };
  pareto_points: Array<{
    name: string;
    uid: number;
    psnr: number;
    ssim: number;
    robustness: number;
    score: number;
    passed_gates: boolean;
  }>;
  generated_at: string;
}

export interface ChainStatus {
  network: string;
  status: string;
  netuid: number | null;
  crv4_enabled: boolean;
  mechanism_count: number;
  mechanism_split: number[];
  evm_registry_contract: string | null;
  evm_chain_id: number;
  drand_chain: string;
  drand_latest_round: number;
  note: string;
}
