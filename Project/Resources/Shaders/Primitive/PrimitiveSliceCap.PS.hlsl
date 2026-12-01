#include "Primitive.hlsli"

// 切断（割る）の切り口のプリミティブ版（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.1）。
// ③段目：印付けでステンシルに印が付いた所だけを、視線と切断面の交点の深度（SV_Depth）で描く

ConstantBuffer<Material> gMaterial : register(b0);

struct PixelOutput
{
    float4 color : SV_TARGET0;
    float depth : SV_Depth;
};

PixelOutput main(VertexOutput input)
{
    SliceClipCapPass(gMaterial.slice, input.worldPos);
    float3 capPoint = SliceCapPoint(gMaterial.slice, input.worldPos);
    PixelOutput output;
    output.color = float4(SliceCapShade(gMaterial.slice, capPoint), 1.0f);
    output.depth = SliceCapDepth(gMaterial.slice, capPoint);
    return output;
}
