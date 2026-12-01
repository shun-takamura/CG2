#include "Object3d.hlsli"

// 切断（割る）の切り口（Shatterline の切断演出。Documents/Tasks/26_ShatterlineSlice.md §3.1）。
// ③段目：②の印付けでステンシルに印が付いた所だけを、視線と切断面の交点の深度（SV_Depth）で描く。
// 印は PSO のステンシルの設定で 0 に戻る。色は Slice.hlsli の SliceCapShade、フォグは本体と同じ。
// カメラ位置と VP は SliceConstants（b8）から読む

#include "Fog.hlsli"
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
    output.color = float4(ApplyFog(SliceCapShade(gSlice, capPoint), capPoint, gSlice.eye.xyz), 1.0f);
    output.depth = SliceCapDepth(gSlice, capPoint);
    return output;
}
