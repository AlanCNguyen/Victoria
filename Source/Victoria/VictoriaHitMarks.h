#pragma once

#include "CoreMinimal.h"
#include "Math/RandomStream.h"

namespace UE::Geometry { class FDynamicMesh3; }

// Flat damage geometry drawn on a surface. Points are 2D offsets that Place maps onto it.
namespace VictoriaHitMarks
{
	// A star of jagged glass cracks around At, reaching roughly Reach centimetres.
	void Cracks(UE::Geometry::FDynamicMesh3& Mesh, TFunctionRef<FVector(FVector2D)> Place, FVector Normal,
		FVector2D At, double Reach, FRandomStream& Random, int32 MaterialID = 0);

	// A ragged disc or, with Inner above zero, a ragged ring.
	void Ragged(UE::Geometry::FDynamicMesh3& Mesh, TFunctionRef<FVector(FVector2D)> Place, FVector Normal,
		double Inner, double Outer, double Jitter, FRandomStream& Random, int32 MaterialID);
}
