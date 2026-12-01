#include "Object3d.hlsli"

// 切断（割る）の印付け（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.1）。
// ②段目：残す側の面を表も裏も、深度を見ずに描いて、PSO のステンシルの設定で 1 枚ごとに印を反転する。
// 色は書かない（PSO で書き込みを止めている）。通常描画と発光パスのどちらのルートシグネチャでも b8 だけ読む

#include "Slice.hlsli"  // b8

float4 main(VertexShaderOutput input) : SV_TARGET0
{
    SliceClipCapPass(gSlice, input.worldPosition);
    return float4(0.0f, 0.0f, 0.0f, 0.0f);
}
