#include "Primitive.hlsli"

// 切断（割る）の印付けのプリミティブ版（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.1）。
// ②段目：残す側の面を表も裏も、深度を見ずに描いて、PSO のステンシルの設定で 1 枚ごとに印を反転する（色は書かない）

ConstantBuffer<Material> gMaterial : register(b0);

float4 main(VertexOutput input) : SV_TARGET0
{
    SliceClipCapPass(gMaterial.slice, input.worldPos);
    return float4(0.0f, 0.0f, 0.0f, 0.0f);
}
