using UnrealBuildTool;

public class Victoria : ModuleRules
{
	public Victoria(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new[] { "GeometryCore", "GeometryFramework", "MeshConversionEngineTypes" });
		if (Target.bBuildEditor)
		{
			PrivateDependencyModuleNames.AddRange(new[] { "BlueprintGraph", "UnrealEd" });
		}

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"AnimationCore",
			"InputCore",
			"EnhancedInput",
			"AIModule",
			"NavigationSystem",
			"ChaosVehicles",
			"PhysicsCore",
			"Slate",
			"SlateCore"
		});
	}
}
