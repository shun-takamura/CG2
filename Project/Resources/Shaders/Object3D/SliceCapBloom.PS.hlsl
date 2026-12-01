#include "Object3d.hlsli"

// 切断（割る）の切り口の発光（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.2）。
// 通常描画の SliceCap.PS と同じ画素・同じ深度で、切り口の色に発光の倍率（eye.w）を掛けて発光 RT に加算する

#include "Slice.hlsli"  // b8

struct PixelShaderOutput
{
    float4 color : SV_TARGET0;
    float depth : SV_Depth;
};

PixelShaderOutput main(VertexShaderOutput input)
{
    SliceClipCapPass(gSlice, input.worldPosition);
    float3 capPoint = SliceCapPoint(gSlice, input.worldPosition);
    PixelShaderOutput output;
    output.color = float4(SliceCapShade(gSlice, capPoint) * gSlice.eye.w, 1.0f);
    output.depth = SliceCapDepth(gSlice, capPoint);
    return output;
}
