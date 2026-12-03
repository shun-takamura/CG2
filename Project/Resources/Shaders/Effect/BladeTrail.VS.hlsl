// BladeTrail.VS.hlsl
// 刃の軌跡（BladeTrailRenderer.cpp）。頂点はワールド座標で来る（CPU が根元・刃先の記録から帯を作る）。
//   age    ：0＝新しい所 〜 1＝消える所
//   side   ：0＝根元 〜 1＝刃先
//   weight ：刃先の速さから決めた濃さ 0〜1（遅い所は見えない）

cbuffer BladeTrailTransform : register(b0)
{
    float4x4 gViewProjection;
};

struct VertexShaderInput
{
    float3 position : POSITION0;
    float age : TEXCOORD0;
    float side : TEXCOORD1;
    float weight : TEXCOORD2;
};

struct VertexShaderOutput
{
    float4 position : SV_POSITION;
    float age : TEXCOORD0;
    float side : TEXCOORD1;
    float weight : TEXCOORD2;
};

VertexShaderOutput main(VertexShaderInput input)
{
    VertexShaderOutput output;
    output.position = mul(float4(input.position, 1.0f), gViewProjection);
    output.age = input.age;
    output.side = input.side;
    output.weight = input.weight;
    return output;
}
