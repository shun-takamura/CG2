#include "Object3d.hlsli"

// 切断（Shatterline の切断演出）の発光パスの本体（Documents/Tasks/26_ShatterlineSlice.md §3.2）。
// 表を向いた残す側の面の溶接線の光だけを発光 RT に加算する（体の色は足さない）。
// 切り口の発光は SliceMark.PS → SliceCapBloom.PS が受け持つ

#include "Slice.hlsli"  // b8

float4 main(VertexShaderOutput input) : SV_TARGET0
{
    return float4(SliceBloomWeld(gSlice, input.worldPosition, normalize(input.normal)), 1.0f);
}
