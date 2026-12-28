#include "VictoriaHighway.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/TextRenderComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float GuardrailY = 800.0f;
	// Invisible wall in front of the treeline, so cars cannot drive through the trunks.
	constexpr float TreelineY = 1350.0f;
	constexpr float MileCm = 160934.0f;
	constexpr int32 FirstMileMarker = 142;
}

AVictoriaHighway::AVictoriaHighway()
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Material(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Terrain(TEXT("/Game/Env/Materials/M_Terrain.M_Terrain"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Forest(TEXT("/Game/Env/Materials/MI_Forest.MI_Forest"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Steel(TEXT("/Game/Env/Materials/M_Galvanized.M_Galvanized"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Rust(TEXT("/Game/Env/Materials/MI_Rust_Cards.MI_Rust_Cards"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Yellow(TEXT("/Game/Env/Materials/MI_Yellow_Cards.MI_Yellow_Cards"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Olive(TEXT("/Game/Env/Materials/MI_Olive_Cards.MI_Olive_Cards"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GreenGrass(TEXT("/Game/Env/Materials/MI_GreenGrass_Cards.MI_GreenGrass_Cards"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Brush(TEXT("/Game/Env/Meshes/SM_Brush.SM_Brush"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PineA(TEXT("/Game/Env/Meshes/SM_PineA.SM_PineA"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PineB(TEXT("/Game/Env/Meshes/SM_PineB.SM_PineB"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PineC(TEXT("/Game/Env/Meshes/SM_PineC.SM_PineC"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> OakA(TEXT("/Game/Env/Meshes/SM_OakA.SM_OakA"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> OakB(TEXT("/Game/Env/Meshes/SM_OakB.SM_OakB"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> GrassPatch(TEXT("/Game/Env/Meshes/SM_Grass.SM_Grass"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> WeedPatch(TEXT("/Game/Env/Meshes/SM_Weeds.SM_Weeds"));
	CubeMesh = Cube.Object;
	CylinderMesh = Cylinder.Object;
	ShapeMaterial = Material.Object;
	TerrainMaterial = Terrain.Object;
	ForestMaterial = Forest.Object;
	SteelMaterial = Steel.Object;
	BrushMesh = Brush.Object;
	GreenGrassMaterial = GreenGrass.Object;
	AutumnMaterials = {Rust.Object, Yellow.Object, Olive.Object};
	TreeMeshes = {PineA.Object, PineB.Object, PineC.Object, OakA.Object, OakB.Object};
	GrassMesh = GrassPatch.Object;
	WeedMesh = WeedPatch.Object;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AVictoriaHighway::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	BuildSky();
	BuildGround();
	BuildVegetation();
	BuildRoadside();
}

UInstancedStaticMeshComponent* AVictoriaHighway::MakeLayer(UStaticMesh* Mesh, UMaterialInterface* Material, bool bCollision)
{
	UInstancedStaticMeshComponent* Layer = NewObject<UInstancedStaticMeshComponent>(this);
	Layer->SetupAttachment(RootComponent);
	Layer->SetStaticMesh(Mesh);
	Layer->SetMaterial(0, Material);
	Layer->SetCollisionProfileName(bCollision ? TEXT("BlockAll") : TEXT("NoCollision"));
	Layer->RegisterComponent();
	return Layer;
}

UInstancedStaticMeshComponent* AVictoriaHighway::MakeColorLayer(const FLinearColor& Color, bool bCollision)
{
	UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(ShapeMaterial, this);
	Material->SetVectorParameterValue(TEXT("Color"), Color);
	return MakeLayer(CubeMesh, Material, bCollision);
}

UHierarchicalInstancedStaticMeshComponent* AVictoriaHighway::MakeFoliageLayer(UStaticMesh* Mesh, float CullDistance, bool bShadows, UMaterialInterface* Leaves)
{
	UHierarchicalInstancedStaticMeshComponent* Layer = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
	Layer->SetupAttachment(RootComponent);
	Layer->SetStaticMesh(Mesh);
	Layer->SetCollisionProfileName(TEXT("NoCollision"));
	Layer->SetCullDistances(FMath::TruncToInt32(CullDistance * 0.85f), FMath::TruncToInt32(CullDistance));
	Layer->SetCastShadow(bShadows);
	if (Mesh && Leaves)
	{
		const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
		for (int32 Slot = 0; Slot < Slots.Num(); ++Slot)
		{
			if (!Slots[Slot].ImportedMaterialSlotName.ToString().StartsWith(TEXT("wood")))
			{
				Layer->SetMaterial(Slot, Leaves);
			}
		}
	}
	Layer->RegisterComponent();
	return Layer;
}

// Basic shapes are 100 cm across, so the instance scale is the size in metres.
// Long boxes are cut up because GPU instance transforms lose axes that are tiny next to the longest one.
void AVictoriaHighway::AddBox(UInstancedStaticMeshComponent* Layer, const FVector& Center, const FVector& Size)
{
	const int32 Pieces = FMath::Max(1, FMath::CeilToInt32(Size.X / 2000.0));
	const FVector PieceSize(Size.X / Pieces, Size.Y, Size.Z);
	for (int32 Piece = 0; Piece < Pieces; ++Piece)
	{
		const FVector Offset((Piece + 0.5) * PieceSize.X - Size.X * 0.5, 0.0, 0.0);
		Layer->AddInstance(FTransform(FRotator::ZeroRotator, Center + Offset, PieceSize / 100.0), /*bWorldSpace*/ true);
	}
}

void AVictoriaHighway::BuildGround()
{
	const float Length = EndX - StartX;
	const float MidX = (StartX + EndX) * 0.5f;

	UInstancedStaticMeshComponent* Terrain = MakeLayer(CubeMesh, TerrainMaterial, true);
	UInstancedStaticMeshComponent* Forest = MakeLayer(CubeMesh, ForestMaterial, true);

	// Every surface tops out at Z = 0 so wheels never catch on a seam.
	AddBox(Terrain, FVector(MidX, 0.0f, -50.0f), FVector(Length, TreelineY * 2.0f, 100.0f));
	for (const float Side : {-1.0f, 1.0f})
	{
		AddBox(Forest, FVector(MidX, Side * (TreelineY + 30000.0f), -50.0f), FVector(Length, 60000.0f, 100.0f));
	}
}

void AVictoriaHighway::BuildVegetation()
{
	// Each tree kind gets a near layer that casts shadows and a far layer that doesn't.
	TArray<UHierarchicalInstancedStaticMeshComponent*> Near, Far;
	auto AddKind = [this, &Near, &Far](UStaticMesh* Mesh, UMaterialInterface* Leaves)
	{
		Near.Add(MakeFoliageLayer(Mesh, 30000.0f, true, Leaves));
		Far.Add(MakeFoliageLayer(Mesh, 65000.0f, false, Leaves));
	};
	for (UStaticMesh* Mesh : TreeMeshes)
	{
		AddKind(Mesh, nullptr);
	}
	// Kinds 0-2 are pines; 3 on are hardwoods, green first and then turning.
	constexpr int32 FirstHardwood = 3;
	AddKind(TreeMeshes[3], AutumnMaterials[0]);
	AddKind(TreeMeshes[4], AutumnMaterials[1]);
	AddKind(TreeMeshes[4], AutumnMaterials[2]);
	TArray<UHierarchicalInstancedStaticMeshComponent*> Brush;
	for (UMaterialInterface* Leaves : AutumnMaterials)
	{
		Brush.Add(MakeFoliageLayer(BrushMesh, 30000.0f, false, Leaves));
	}
	UHierarchicalInstancedStaticMeshComponent* Grass = MakeFoliageLayer(GrassMesh, 9000.0f, false);
	UHierarchicalInstancedStaticMeshComponent* Weeds = MakeFoliageLayer(WeedMesh, 9000.0f, false);
	UHierarchicalInstancedStaticMeshComponent* GreenGrass = MakeFoliageLayer(GrassMesh, 9000.0f, false, GreenGrassMaterial);

	// Fixed seed: the same treeline every run, including after a retry.
	FRandomStream Random(1776);
	auto Place = [&Random](UHierarchicalInstancedStaticMeshComponent* Layer, float X, float Y, float Scale, float Height)
	{
		const FRotator Yaw(0.0f, Random.FRandRange(0.0f, 360.0f), 0.0f);
		Layer->AddInstance(FTransform(Yaw, FVector(X, Y, 0.0f), FVector(Scale, Scale, Scale * Height)), /*bWorldSpace*/ true);
	};
	// Mostly olive undergrowth, with the odd rust or straw-yellow bush.
	auto PlaceBrush = [&Random, &Brush, &Place](float X, float Y, float Scale)
	{
		const float Pick = Random.FRand();
		Place(Brush[Pick < 0.2f ? 0 : Pick < 0.35f ? 1 : 2], X, Y, Scale, Random.FRandRange(0.8f, 1.4f));
	};

	struct FRow { float Y; float Spacing; float Jitter; };
	const FRow Rows[] = {{1600.0f, 480.0f, 200.0f}, {2200.0f, 560.0f, 250.0f}, {3100.0f, 700.0f, 350.0f},
		{4400.0f, 800.0f, 500.0f}, {6200.0f, 800.0f, 700.0f}, {8600.0f, 900.0f, 900.0f}, {12000.0f, 600.0f, 1500.0f}};

	for (const float Side : {-1.0f, 1.0f})
	{
		for (int32 Row = 0; Row < UE_ARRAY_COUNT(Rows); ++Row)
		{
			for (float X = StartX; X < EndX; X += Rows[Row].Spacing)
			{
				// Mostly tall loblolly pine, with turning hardwoods mixed in along the edge of the woods.
				const bool bHardwood = Random.FRand() < (Row == 0 ? 0.35f : 0.18f);
				const int32 Kind = bHardwood ? Random.RandRange(FirstHardwood, Near.Num() - 1) : Random.RandRange(0, FirstHardwood - 1);
				const float Scale = bHardwood ? Random.FRandRange(2.0f, 3.2f) : Random.FRandRange(0.85f, 1.3f);
				Place(Row < 2 ? Near[Kind] : Far[Kind], X + Random.FRandRange(-220.0f, 220.0f),
					Side * (Rows[Row].Y + Random.FRandRange(-Rows[Row].Jitter, Rows[Row].Jitter)), Scale, 1.0f);
			}
		}

		// A hardwood understory closes the gaps between the pine trunks.
		for (float X = StartX; X < EndX; X += 420.0f)
		{
			Place(Far[Random.RandRange(FirstHardwood, Far.Num() - 1)], X + Random.FRandRange(-200.0f, 200.0f),
				Side * Random.FRandRange(1900.0f, 5200.0f), Random.FRandRange(1.1f, 2.2f), 1.0f);
		}

		// Two belts of brush block the view under the crowns.
		for (float X = StartX; X < EndX; X += 150.0f)
		{
			PlaceBrush(X + Random.FRandRange(-60.0f, 60.0f), Side * Random.FRandRange(1360.0f, 1750.0f),
				Random.FRandRange(0.6f, 1.2f));
		}
		for (float X = StartX; X < EndX; X += 260.0f)
		{
			PlaceBrush(X + Random.FRandRange(-100.0f, 100.0f), Side * Random.FRandRange(2400.0f, 3800.0f),
				Random.FRandRange(1.5f, 2.6f));
		}

		for (float X = StartX; X < EndX; X += 150.0f)
		{
			for (const float Y : {630.0f, 770.0f, 920.0f, 1080.0f, 1240.0f})
			{
				const float Height = Y < 700.0f ? Random.FRandRange(0.6f, 0.9f) : Random.FRandRange(0.9f, 1.8f);
				// Green patches drift through the straw.
				const bool bGreen = FMath::PerlinNoise2D(FVector2D(X / 1700.0f, Side * Y / 600.0f)) + Random.FRandRange(-0.2f, 0.2f) > 0.05f;
				Place(bGreen ? GreenGrass : Grass, X + Random.FRandRange(-60.0f, 60.0f), Side * (Y + Random.FRandRange(-60.0f, 60.0f)),
					Random.FRandRange(0.8f, 1.15f), Height);
			}
			// Ragged tufts creeping into the clay.
			if (Random.FRand() < 0.6f)
			{
				Place(Grass, X, Side * Random.FRandRange(450.0f, 560.0f), Random.FRandRange(0.2f, 0.45f), 0.6f);
			}
			if (Random.FRand() < 0.5f)
			{
				Place(Weeds, X, Side * Random.FRandRange(850.0f, 1350.0f), Random.FRandRange(0.8f, 1.8f), 1.0f);
			}
		}
	}
}

void AVictoriaHighway::BuildRoadside()
{
	const float Length = EndX - StartX;
	const float MidX = (StartX + EndX) * 0.5f;

	UInstancedStaticMeshComponent* Steel = MakeLayer(CubeMesh, SteelMaterial, true);
	UInstancedStaticMeshComponent* Posts = MakeColorLayer(FLinearColor(0.18f, 0.18f, 0.18f), false);
	UInstancedStaticMeshComponent* Signs = MakeColorLayer(FLinearColor(0.005f, 0.09f, 0.03f), false);
	UInstancedStaticMeshComponent* Timber = MakeColorLayer(FLinearColor(0.09f, 0.055f, 0.032f), false);
	UInstancedStaticMeshComponent* Wires = MakeColorLayer(FLinearColor(0.015f, 0.015f, 0.015f), false);
	UInstancedStaticMeshComponent* Barrier = MakeColorLayer(FLinearColor::Black, true);
	Barrier->SetVisibility(false);

	for (const float Side : {-1.0f, 1.0f})
	{
		AddBox(Barrier, FVector(MidX, Side * TreelineY, 100.0f), FVector(Length, 40.0f, 200.0f));

		// Guardrail comes and goes, as it does over creeks and drop-offs.
		for (float Run = StartX + (Side > 0.0f ? 12000.0f : 40000.0f); Run < EndX; Run += 80000.0f)
		{
			const float RunLength = FMath::Min(24000.0f, EndX - Run);
			// A W-beam: a thin web with two ribs standing proud of it toward the road.
			AddBox(Steel, FVector(Run + RunLength * 0.5f, Side * GuardrailY, 62.0f), FVector(RunLength, 3.0f, 31.0f));
			for (const float Z : {53.0f, 71.0f})
			{
				AddBox(Steel, FVector(Run + RunLength * 0.5f, Side * (GuardrailY - 4.0f), Z), FVector(RunLength, 6.0f, 9.0f));
			}
			for (float X = Run; X < Run + RunLength; X += 400.0f)
			{
				AddBox(Posts, FVector(X, Side * (GuardrailY + 10.0f), 35.0f), FVector(12.0f, 12.0f, 80.0f));
			}
		}
	}

	// Utility poles and lines down the left-hand side.
	for (float X = StartX; X < EndX; X += 4500.0f)
	{
		AddBox(Timber, FVector(X, -1150.0f, 525.0f), FVector(28.0f, 28.0f, 1050.0f));
		AddBox(Timber, FVector(X, -1150.0f, 985.0f), FVector(12.0f, 220.0f, 12.0f));
	}
	for (const float Y : {-1245.0f, -1150.0f, -1055.0f})
	{
		AddBox(Wires, FVector(MidX, Y, 996.0f), FVector(Length, 2.5f, 2.5f));
	}

	// A marker every tenth of a mile on the right-hand shoulder.
	int32 Tenth = 0;
	for (float X = 2500.0f; X < EndX; X += MileCm / 10.0f, ++Tenth)
	{
		AddBox(Posts, FVector(X, 720.0f, 60.0f), FVector(8.0f, 8.0f, 120.0f));
		AddBox(Signs, FVector(X, 720.0f, 160.0f), FVector(4.0f, 50.0f, 95.0f));

		UTextRenderComponent* Text = NewObject<UTextRenderComponent>(this);
		Text->SetupAttachment(RootComponent);
		Text->SetText(FText::FromString(FString::Printf(TEXT("MILE<br>%d.%d"), FirstMileMarker + Tenth / 10, Tenth % 10)));
		Text->SetWorldSize(20.0f);
		Text->SetHorizontalAlignment(EHTA_Center);
		Text->SetVerticalAlignment(EVRTA_TextCenter);
		Text->SetTextRenderColor(FColor::White);
		Text->SetRelativeLocationAndRotation(FVector(X - 3.0f, 720.0f, 160.0f), FRotator(0.0f, 180.0f, 0.0f));
		Text->RegisterComponent();
	}
}

void AVictoriaHighway::BuildSky()
{
	// Clear late-morning autumn sun, warm and fairly low.
	UDirectionalLightComponent* Sun = NewObject<UDirectionalLightComponent>(this);
	Sun->SetupAttachment(RootComponent);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->SetWorldRotation(FRotator(-44.0f, 40.0f, 0.0f));
	Sun->SetIntensity(8.0f);
	Sun->SetLightColor(FLinearColor(1.0f, 0.93f, 0.83f));
	Sun->SetAtmosphereSunLight(true);
	Sun->DynamicShadowDistanceMovableLight = 12000.0f;
	Sun->DynamicShadowCascades = 3;
	Sun->RegisterComponent();

	USkyAtmosphereComponent* Atmosphere = NewObject<USkyAtmosphereComponent>(this);
	Atmosphere->SetupAttachment(RootComponent);
	// Vivid blue overhead, with a light warm haze that only builds up toward the horizon.
	Atmosphere->SetSkyLuminanceFactor(FLinearColor(0.38f, 0.68f, 1.5f));
	Atmosphere->SetMieScatteringScale(0.012f);
	Atmosphere->SetMieScattering(FLinearColor(1.0f, 0.85f, 0.66f));
	Atmosphere->SetMieAnisotropy(0.55f);
	Atmosphere->RegisterComponent();

	USkyLightComponent* SkyLight = NewObject<USkyLightComponent>(this);
	SkyLight->SetupAttachment(RootComponent);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;
	SkyLight->SetIntensity(3.3f);
	// Takes the blue out of the shade, as the camera does in the reference video.
	SkyLight->SetLightColor(FLinearColor(1.0f, 0.82f, 0.56f));
	SkyLight->RegisterComponent();

	UExponentialHeightFogComponent* Fog = NewObject<UExponentialHeightFogComponent>(this);
	Fog->SetupAttachment(RootComponent);
	Fog->SetFogDensity(0.003f);
	// The quick height falloff keeps the haze low on the horizon and the zenith clear.
	Fog->SetFogMaxOpacity(0.6f);
	Fog->SetFogHeightFalloff(0.5f);
	Fog->SetFogInscatteringColor(FLinearColor(0.85f, 0.68f, 0.5f));
	Fog->RegisterComponent();
}
