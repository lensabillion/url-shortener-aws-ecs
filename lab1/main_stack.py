import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_ecs as ecs,
    aws_ecr_assets as ecr_assets,
    aws_ec2 as ec2,
    aws_iam as iam,
    aws_efs as efs,
    aws_ses as ses,
    CfnParameter,
    Duration,
    aws_elasticloadbalancingv2 as elbv2,
    aws_autoscaling as autoscaling,
)
from constructs import Construct


class Lab1Stack(Stack):
    API_SERVER_PORT = 8080 # Must match the one exposed in the Dockerfile
    MIN_TASK_COUNT = 3

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        sys_admin_email = CfnParameter(self, "SysAdminAddress", type="String")

        ses.EmailIdentity(self, "SysAdminIdentity",
            identity=ses.Identity.email(sys_admin_email.value_as_string)
        )

        # TODO: retrieve account's default VPC
        vpc = ec2.Vpc.from_lookup(self, id="DefaultVpc", is_default=True)

        # TODO: create Auto Scaling group
        asg = autoscaling.AutoScalingGroup(
            self, "ASG",
            vpc=vpc,
            instance_type=ec2.InstanceType("t4g.small"),
            machine_image=ecs.EcsOptimizedImage.amazon_linux2(ecs.AmiHardwareType.ARM),
            min_capacity=self.MIN_TASK_COUNT,
            max_capacity=6,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PUBLIC,
                one_per_az=True,
            ),
        )

        # TODO: create ASG capacity provider for ECS
        capacity_provider = ecs.AsgCapacityProvider(
            self, "ApiServerCapacityProvider",
            auto_scaling_group=asg,
            capacity_provider_name="ApiServerCapacityProvider",
            enable_managed_termination_protection=False
        )

        # TODO: create ECS cluster
        cluster = ecs.Cluster(
            self, "Cluster",
            vpc=vpc,
            cluster_name="ApiServerCluster"
        )

        # TODO: add capacity provider to cluster
        cluster.add_asg_capacity_provider(
            capacity_provider
        )

        # Create the EFS file system for shared storage across containers
        file_system = efs.FileSystem(
            self, "ApiServerEfs",
            vpc=vpc,
            removal_policy=cdk.RemovalPolicy.DESTROY,  # delete when stack is destroyed
        )
        # Allow the ASG instances to connect to EFS over NFS
        file_system.connections.allow_default_port_from(asg)
        """
        Here we are defining a Docker image with the contents of the specified directory.
        CDK will build the image and push it to ECR automatically upon CDK deploy
        
        Note: don't modify this block of code
        """
        api_server_image_asset = ecr_assets.DockerImageAsset(
            self, 'ApiServerImageAsset',
            directory='assets/api_server',
            asset_name='ApiServerImageAsset',
            platform=ecr_assets.Platform.LINUX_ARM64
        )

        monitoring_image_asset = ecr_assets.DockerImageAsset(
            self, 'MonitoringImageAsset',
            directory='assets/monitoring',
            asset_name='MonitoringImageAsset',
            platform=ecr_assets.Platform.LINUX_ARM64,
        )
        """
        Below we define the ECS task role that grants containers in the task permission to call AWS APIs on your behalf,
        and the execution role that grants the ECS agent permission to call AWS APIs on your behalf.
        
        Note: don't modify this block of code
        """
        task_role = iam.Role(
            self, "ApiServerTaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        )
       
        execution_role = iam.Role(
            self, "ExecutionRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonECSTaskExecutionRolePolicy"
                )
            ],
        )
        # Monitoring task definition
        monitoring_task_role = iam.Role(
            self, "MonitoringTaskRole",
            assumed_by=iam.ServicePrincipal("ecs-tasks.amazonaws.com"),
        )

        monitoring_task_role.add_to_policy(
            iam.PolicyStatement(
                actions=["cloudwatch:GetMetricStatistics"],
                resources=["*"],
            )
        )

        monitoring_task_role.add_to_policy(
            iam.PolicyStatement(
                actions=["ses:SendEmail"],
                resources=[f"arn:aws:ses:{self.region}:{self.account}:identity/{sys_admin_email.value_as_string}"],
            )
        )
        monitoring_task_def = ecs.TaskDefinition(
            self, "MonitoringTaskDef",
            compatibility=ecs.Compatibility.EC2,
            task_role=monitoring_task_role,
            execution_role=execution_role,  # reuse the same execution role
        )

        monitoring_task_def.add_container(
            "MonitoringContainer",
            image=ecs.ContainerImage.from_docker_image_asset(monitoring_image_asset),
            memory_limit_mib=256,   # smaller, it's a short-lived task
            cpu=128,
            logging=ecs.LogDrivers.aws_logs(stream_prefix="Monitoring"),
            environment={
                "SYS_ADMIN_EMAIL": sys_admin_email.value_as_string,
                "ASG_NAME": asg.auto_scaling_group_name,
                "AWS_REGION": self.region,
            },
        )
         # Allow the API task to launch the monitoring task
        task_role.add_to_policy(
            iam.PolicyStatement(
                actions=["ecs:RunTask"],
                resources=[monitoring_task_def.task_definition_arn],
            )
        )

        # Allow the API task to pass the monitoring task's roles to ECS
        task_role.add_to_policy(
            iam.PolicyStatement(
                actions=["iam:PassRole"],
                resources=[
                    monitoring_task_role.role_arn,
                    execution_role.role_arn,
                ],
            )
        )

        # API task definition
        # TODO: create the ECS task definition with the two roles defined above
        task_definition = ecs.TaskDefinition(
            self, "ApiServerTaskDef",
            compatibility=ecs.Compatibility.EC2,
            task_role=task_role,
            execution_role=execution_role)
        
        # Register the EFS file system as a volume on the task
        task_definition.add_volume(
            name="urls",
            efs_volume_configuration=ecs.EfsVolumeConfiguration(
                file_system_id=file_system.file_system_id,
            ),
        )
        # TODO: add a container to the task definition using the image asset defined earlier
        container = task_definition.add_container(
            "ApiServerContainer",
            image=ecs.ContainerImage.from_docker_image_asset(api_server_image_asset),
            memory_limit_mib=512,
            cpu=256,
            logging=ecs.LogDrivers.aws_logs(stream_prefix="ApiServer"),
            environment={
                "FILE_PATH": "/data/urls.json",
                "CLUSTER_NAME": cluster.cluster_name,
                "MONITORING_TASK_DEF_ARN": monitoring_task_def.task_definition_arn,
                "AWS_REGION": self.region,
            },
        )
        # Mount the EFS volume inside the container at /data
        container.add_mount_points(
            ecs.MountPoint(
                container_path="/data",
                source_volume="urls",
                read_only=False,
            )
        )
        """
        Here we define which ports the container exposes (those our app listens on)
        
        Note: don't modify this block of code
        """
        container.add_port_mappings(ecs.PortMapping(container_port=self.API_SERVER_PORT, host_port=self.API_SERVER_PORT))

        """
        Here we create a security group for the ALB that will front the ECS service,
        allowing inbound HTTP requests, and all outbound traffic.
        We also allow the ALB to reach the ASG
        
        Note: don't modify this block of code
        """
        alb_sg = ec2.SecurityGroup(self, "AlbSg", vpc=vpc, allow_all_outbound=True)
        alb_sg.add_ingress_rule(ec2.Peer.any_ipv4(), ec2.Port.tcp(80))
        asg.connections.allow_from(alb_sg, ec2.Port.tcp(self.API_SERVER_PORT))

        """
        Here we are creating the ALB that will front the ECS service,
        along with a listener on HTTP port
        """
        alb = elbv2.ApplicationLoadBalancer(
            self, "Alb",
            vpc=vpc,
            internet_facing=True,
            security_group=alb_sg,
            load_balancer_name='ApiServerServiceLB'
        )

        listener = alb.add_listener("Listener", port=80, open=False)

        # TODO: create the ECS service
        service = ecs.Ec2Service(
            self, "ApiServerService",
            cluster=cluster,
            task_definition=task_definition,
            desired_count=self.MIN_TASK_COUNT,
            placement_strategies=[
                ecs.PlacementStrategy.spread_across("attribute:ecs.availability-zone"),
                ecs.PlacementStrategy.spread_across_instances(),
            ],
        )
        
        # Add auto scaling to the service
        scaling = service.auto_scale_task_count(
            min_capacity=self.MIN_TASK_COUNT,
            max_capacity=6,
        )

        scaling.scale_on_cpu_utilization(
            "CpuScaling",
            target_utilization_percent=70,
            scale_in_cooldown=Duration.seconds(60),
            scale_out_cooldown=Duration.seconds(60),
        )


        """
        Here we define the service as a target for the listener.
        
        Note: don't modify this block of code
        """
        listener.add_targets(
            "ServiceTarget",
            port=self.API_SERVER_PORT,
            targets=[service],
            health_check=elbv2.HealthCheck(
                path="/health",
                interval=Duration.seconds(30),
            ),
            deregistration_delay=Duration.seconds(30),
        )
