#include "Primitive.hlsli"

// 切断（割る）の切り口の発光のプリミティブ版（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.2）。
// 通常描画の PrimitiveSliceCap.PS と同じ画素・同じ深度で、発光の倍率（eye.w）を掛けて発光 RT に加算する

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
    output.color = float4(SliceCapShade(gMaterial.slice, capPoint) * gMaterial.slice.eye.w, 1.0f);
    output.depth = SliceCapDepth(gMaterial.slice, capPoint);
    return output;
}
