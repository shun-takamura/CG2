#include "Primitive.hlsli"

// 切断（Shatterline の切断演出）の発光パスの本体のプリミティブ版（Documents/Tasks/26_ShatterlineSlice.md §3.2）。
// 表を向いた残す側の面の溶接線の光だけを発光 RT に加算する（体の色は足さない）

ConstantBuffer<Material> gMaterial : register(b0);

float4 main(VertexOutput input) : SV_TARGET0
{
    return float4(SliceBloomWeld(gMaterial.slice, input.worldPos, normalize(input.normal)), 1.0f);
}
